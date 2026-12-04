# utils/usecase_api.py
#
# Public GraphQL lookups for the consumer use case tests. Everything is one
# or two POSTs (aliased fields) rather than one per use case: the backend
# allows 1000 POST/hour per IP, and a per-use-case loop spent a seventh of
# that on every module that needed it.

import requests

from tests.api.client import _request_with_retries


# The API refuses a query over 20 aliases, 1000 tokens or 16384 characters (DataSpaceBackend#358),
# so aliased lookups are sent in chunks this size.
BATCH = 20


def chunked(items, size=BATCH):
    items = list(items)
    return [items[i : i + size] for i in range(0, len(items), size)]


def _post(api, query, timeout=30):
    # Read-only queries, so a 502/503/504 from an overloaded dev is safe to retry.
    r = _request_with_retries(requests.post, f"{api.rstrip('/')}/api/graphql", json={"query": query}, timeout=timeout)
    r.raise_for_status()
    return r.json()


def gql(api, query, timeout=30):
    body = _post(api, query, timeout)
    assert not body.get("errors"), body["errors"]
    return body["data"]


def published_usecase_ids(api):
    rows = gql(api, "{ useCases(pagination:{limit:500}){ id status } }")["useCases"]
    return [u["id"] for u in rows if u["status"] == "PUBLISHED"]


def dashboards_by_usecase(api):
    """{use case id: [{id, name, link}]} for published use cases that have any dashboard."""
    found = {}
    for ids in chunked(published_usecase_ids(api)):
        for _ in range(3):
            fields = " ".join(f"u{i}: usecaseDashboards(usecaseId:{i}){{ id name link }}" for i in ids)
            body = _post(api, "{ " + fields + " }")
            errors = body.get("errors") or []
            # Another test can delete a use case between the two calls; one missing id nulls the whole response.
            gone = {e["path"][0][1:] for e in errors if "does not exist" in e["message"] and e.get("path")}
            if not gone or len(gone) < len(errors):
                break
            ids = [i for i in ids if str(i) not in gone]
        assert not errors, errors
        data = body["data"]
        found.update({i: data[f"u{i}"] for i in ids if data[f"u{i}"]})
    return found
