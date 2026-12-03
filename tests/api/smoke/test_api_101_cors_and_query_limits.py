# tests/api/smoke/test_api_101_cors_and_query_limits.py
#
# DataSpaceBackend#289: the API must not hand an arbitrary Origin credentialed CORS access,
# while the app's own frontend keeps it. DataSpaceBackend#328: one GraphQL request must not
# buy unbounded work, so 2000 aliases or a 30-deep selection is refused before it runs.
# Five anonymous requests per run; the oversized queries are sent once each.

import os

import pytest
import requests

pytestmark = [pytest.mark.api, pytest.mark.smoke]

EVIL = "https://evil.example"
ALIASES = "{ " + " ".join(f"a{i}: __typename" for i in range(2000)) + " }"
DEEP = '{ organization(id: "1") { id ' + "parentId { " * 30 + "id" + " }" * 30 + " } }"


def _cors(api_base_url, method, origin):
    headers = {"Origin": origin}
    if method == "options":
        headers.update({"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type"})
    resp = requests.request(method, f"{api_base_url}/api/graphql", json={"query": "{ __typename }"}, headers=headers, timeout=30)
    return resp.headers.get("Access-Control-Allow-Origin", ""), resp.headers.get("Access-Control-Allow-Credentials", "").lower() == "true"


def assert_refused(status, body, what):
    """Refused = a 4xx, or errors raised before execution (validation errors carry no path) and no answer."""
    if 400 <= status < 500:
        return
    errors = body.get("errors") or []
    answered = len(body.get("data") or {})
    assert errors and not any(e.get("path") for e in errors) and not answered, (
        f"{what} was executed: HTTP {status}, {answered} top-level fields answered, errors {[e.get('message', '')[:60] for e in errors]}")


@pytest.mark.parametrize("method", ["options", "post"])
def test_api_101a_cors_does_not_trust_an_arbitrary_origin(api_base_url, method):
    allow, creds = _cors(api_base_url, method, EVIL)
    assert not (allow == EVIL and creds), f"{method.upper()} /api/graphql reflects Origin {EVIL} with credentials allowed"


def test_api_101b_cors_still_allows_the_frontend(api_base_url):
    origin = os.getenv("HOME_URL_DEV", "").rstrip("/")
    if not origin:
        pytest.skip("HOME_URL_DEV not set")
    allow, _ = _cors(api_base_url, "options", origin)  # the frontend sends a bearer token, never cookies: no credentials needed
    assert allow == origin, f"preflight from the frontend {origin} got ACAO={allow!r}"


@pytest.mark.parametrize("what,query", [("2000 aliases of __typename", ALIASES), ("a 30-deep parentId selection", DEEP)],
                         ids=["aliases", "depth"])
def test_api_101c_oversized_query_is_refused(api_base_url, what, query):
    resp = requests.post(f"{api_base_url}/api/graphql", json={"query": query}, timeout=60)
    body = resp.json() if resp.headers.get("Content-Type", "").startswith("application/json") else {}
    assert_refused(resp.status_code, body, what)
