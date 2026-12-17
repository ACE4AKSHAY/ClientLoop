"""GitHub REST transport. The local adapter can use an already signed-in gh CLI."""

import json
import re
import subprocess
import time

import httpx
from fastapi import HTTPException

from app.core.config import cfg


class NotDispatched(HTTPException):
    """The CLI could not start, so a fresh approval is safe."""

    def __init__(self):
        super().__init__(
            503, "GitHub CLI could not start. Check the installation and retry approval."
        )


class GitHub:
    def __init__(self, org):
        if str(org) != cfg.github_organization_id or not re.fullmatch(
            r"[\w-]+/[\w.-]+", cfg.github_repository
        ):
            raise HTTPException(409, "This workspace has no approved GitHub destination.")
        self.repo = cfg.github_repository
        if not cfg.github_token and not (cfg.github_use_cli and cfg.app_mode == "local"):
            raise HTTPException(409, "Configure GitHub on the server.")

    def request(self, path="", data=None):
        method = "GET" if data is None else "POST"
        endpoint = "/repos/" + self.repo + path
        for attempt in range(2):
            try:
                if cfg.github_token:
                    r = httpx.request(
                        method,
                        "https://api.github.com" + endpoint,
                        headers={
                            "Authorization": "Bearer " + cfg.github_token,
                            "Accept": "application/vnd.github+json",
                        },
                        json=data,
                        timeout=20,
                    )
                    if (
                        r.status_code == 429
                        or r.headers.get("x-ratelimit-remaining") == "0"
                        and r.status_code == 403
                    ):
                        raise HTTPException(429, "GitHub rate limit reached. Retry after reset.")
                    r.raise_for_status()
                    return r.json()
                command = ["gh", "api", endpoint, "--method", method]
                if data is not None:
                    command += ["--input", "-"]
                try:
                    out = subprocess.run(
                        command,
                        input=json.dumps(data) if data is not None else None,
                        text=True,
                        encoding="utf-8",
                        capture_output=True,
                        timeout=25,
                        check=False,
                    )
                except OSError as exc:
                    raise NotDispatched() from exc
                if out.returncode:
                    if "rate limit" in out.stderr.lower():
                        raise HTTPException(429, "GitHub rate limit reached.")
                    raise HTTPException(502, "GitHub CLI did not confirm the request.")
                return json.loads(out.stdout)
            except (httpx.HTTPError, OSError, subprocess.TimeoutExpired, ValueError) as exc:
                if data is not None or attempt:
                    raise HTTPException(502, "GitHub did not confirm the request.") from exc
                time.sleep(0.5)
        raise HTTPException(502, "GitHub unavailable.")

    def inspect(self):
        info = self.request()
        if (
            info["full_name"].lower() != self.repo.lower()
            or not info["has_issues"]
            or info.get("archived")
        ):
            raise HTTPException(409, "Repository must be active with Issues enabled.")
        return {
            "repository": info["full_name"],
            "private": info["private"],
            "url": info["html_url"],
            "collaborators": [c["login"] for c in self.request("/collaborators?per_page=100")],
            "labels": [l["name"] for l in self.request("/labels?per_page=100")],
        }

    def create(self, ticket, assignee):
        data = {
            "title": ticket["title"],
            "body": ticket["body"] + "\n\n<!-- clientloop:" + str(ticket["id"]) + " -->",
        }
        if assignee:
            data["assignees"] = [assignee]
        return self.request("/issues", data)

    def find(self, tid):
        marker = "<!-- clientloop:" + str(tid) + " -->"
        for page in range(1, 6):
            rows = self.request(f"/issues?state=all&per_page=100&page={page}")
            for row in rows:
                if "pull_request" not in row and marker in (row.get("body") or ""):
                    return row
            if len(rows) < 100:
                break
        raise HTTPException(
            409, "No matching issue found. Inspect GitHub before retrying an uncertain submission."
        )
