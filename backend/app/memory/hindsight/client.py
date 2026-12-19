"""Small REST boundary. Stable document IDs make retention retries safe."""

import time

import httpx

from app.core.config import cfg
from app.services.providers import HINDSIGHT_CLOUD


class Hindsight:
    def __init__(self, bank, *, account=None):
        self._key = account.reveal() if account else cfg.hindsight_api_key
        if not self._key:
            raise RuntimeError("Hindsight key missing")
        url = HINDSIGHT_CLOUD if account and account.managed else cfg.hindsight_url
        self.url = url.rstrip("/") + "/v1/default/banks/" + bank

    def call(self, path, payload=None, method="POST"):
        for attempt in range(2):
            try:
                r = httpx.request(
                    method,
                    self.url + path,
                    json=payload,
                    timeout=50,
                    headers={"Authorization": "Bearer " + self._key},
                )
                if method == "DELETE" and r.status_code == 404:
                    return {}
                if attempt == 0 and (r.status_code == 429 or r.status_code >= 500):
                    time.sleep(2)
                    continue
                r.raise_for_status()
                return r.json() if r.content else {}
            except (httpx.TimeoutException, httpx.NetworkError):
                if attempt:
                    raise
        raise RuntimeError("Hindsight unavailable")

    def retain(self, m):
        shared = m["category"] == "shared"
        scope = m["organization_id"] if shared else m["project_id"]
        result = self.call(
            "/memories",
            {
                "async": False,
                "items": [
                    {
                        "document_id": str(m["id"]),
                        "content": m["content"],
                        "timestamp": m["occurred_at"].isoformat(),
                        "context": m["category"],
                        "metadata": {"category": "shared"}
                        if shared
                        else {"source_id": str(m["source_id"]), "category": m["category"]},
                        "tags": ["project:" + str(scope)],
                    }
                ],
            },
        )
        if not result.get("success") or result.get("async"):
            raise RuntimeError("Retention unconfirmed")

    def query(self, project, text, reflect=False):
        data = {
            "query": text,
            "budget": "low",
            "max_tokens": 1300,
            "tags": ["project:" + str(project)],
            "tags_match": "all_strict",
        }
        if reflect:
            out = self.call(
                "/reflect",
                {
                    **data,
                    "include": {"facts": {}},
                    "fact_types": ["world", "experience"],
                    "exclude_mental_models": True,
                },
            )
            sources = out.get("based_on") or {}
            # Only document-backed memories can be checked against the client ledger.
            other = sources.get("mental_models") or sources.get("directives")
            return sources.get("memories") or [], None if other else out.get("text")
        try:
            out = self.call("/memories/recall", {**data, "types": ["world", "experience"]})
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 404 and self.bank_missing():
                return [], None
            raise
        return out["results"], None

    def bank_missing(self):
        try:
            self.call("/stats", method="GET")
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 404:
                return True
            raise
        return False

    def remove(self, document):
        self.call("/documents/" + str(document), method="DELETE")
