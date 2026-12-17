"""GitHub REST transport. The local adapter can use an already signed-in gh CLI."""

import json
import re
import subprocess
import time
from datetime import datetime, timedelta

import httpx
from fastapi import HTTPException

from app.core.config import cfg


class Rejected(HTTPException):
    """Definitive refusal. Timeouts and ambiguous responses must never use this path."""


class NotDispatched(Rejected):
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
        endpoint = path if path == "/user" else "/repos/" + self.repo + path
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
                        raise Rejected(429, "GitHub rate limit reached. Retry after reset.")
                    if data is not None and r.status_code in (400, 401, 403, 404, 410, 422):
                        raise Rejected(
                            409, "GitHub rejected the issue. Check permissions and the draft."
                        )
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
                    if "(HTTP 429)" in out.stderr or (
                        "(HTTP 403)" in out.stderr and "rate limit" in out.stderr.lower()
                    ):
                        raise Rejected(429, "GitHub rate limit reached. Retry after reset.")
                    if data is not None and re.search(
                        r"\(HTTP (400|401|403|404|410|422)\)", out.stderr
                    ):
                        raise Rejected(
                            409, "GitHub rejected the issue. Check permissions and the draft."
                        )
                    raise HTTPException(502, "GitHub CLI did not confirm the request.")
                return json.loads(out.stdout)
            except (httpx.HTTPError, OSError, subprocess.TimeoutExpired, ValueError) as exc:
                if data is not None or attempt:
                    raise HTTPException(502, "GitHub did not confirm the request.") from exc
                time.sleep(0.5)
        raise HTTPException(502, "GitHub unavailable.")

    def destination(self):
        info = self.request()
        if (
            info["full_name"].lower() != self.repo.lower()
            or not info["has_issues"]
            or info.get("archived")
        ):
            raise HTTPException(409, "Repository must be active with Issues enabled.")
        if info.get("visibility") not in ("public", "private", "internal"):
            raise HTTPException(409, "GitHub could not confirm the repository audience.")
        return {
            "id": info["id"],
            "repository": info["full_name"],
            "private": info["private"],
            "visibility": info["visibility"],
            "url": info["html_url"],
        }

    def inspect(self):
        return {
            **self.destination(),
            "collaborators": [c["login"] for c in self.request("/collaborators?per_page=100")],
            "labels": [l["name"] for l in self.request("/labels?per_page=100")],
        }

    @staticmethod
    def body(ticket):
        return ticket["body"] + "\n\n<!-- clientloop:" + str(ticket["publication_id"]) + " -->"

    def create(self, ticket, assignee):
        data = {
            "title": ticket["title"],
            "body": self.body(ticket),
        }
        if assignee:
            data["assignees"] = [assignee]
        return self.request("/issues", data)

    def find(self, ticket):
        if not ticket["publication_id"] or not ticket["publication_author"]:
            raise HTTPException(
                409, "Legacy submission. Review its GitHub history with the operator."
            )
        marker = "<!-- clientloop:" + str(ticket["publication_id"]) + " -->"
        cutoff = ticket["publication_started_at"] - timedelta(minutes=1)
        found = None
        for page in range(1, 6):
            rows = self.request(
                f"/issues?state=all&sort=created&direction=desc&per_page=100&page={page}"
            )
            for row in rows:
                if datetime.fromisoformat(row["created_at"]) < cutoff:
                    return found
                if "pull_request" in row or marker not in (row.get("body") or ""):
                    continue
                if (
                    found
                    or (row.get("user") or {}).get("id") != ticket["publication_author"]
                    or row.get("title") != ticket["title"]
                    or row["body"] != self.body(ticket)
                ):
                    raise HTTPException(
                        409, "Conflicting GitHub evidence. Inspect the issue and author."
                    )
                found = row
            if len(rows) < 100:
                return found
        raise HTTPException(409, "Search limit reached. Inspect the repository with the operator.")
