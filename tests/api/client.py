# tests/api/client.py
#
# Reusable HTTP clients for DataSpace REST and GraphQL API testing.

from __future__ import annotations

import time

import requests

# Gateway statuses that mean nginx gave up waiting for the backend, not that
# the API answered. Retried rather than asserted on.
GATEWAY_STATUSES = (502, 503, 504)

# Longer than nginx's own 60s proxy timeout, so a slow response arrives as a
# status code instead of a client-side ReadTimeout.
DEFAULT_TIMEOUT = 90
RETRIES = 3


def _request_with_retries(fn, url, **kwargs):
    """Issue a request, retrying only gateway timeouts.

    The dev backend is intermittently slow on authenticated routes - measured
    8.3s, 8.3s and 50.3s on consecutive calls to /api/activities/user/, and
    similar on the token exchange - so requests cross nginx's 60s timeout at
    random and surface as 504. Retrying those keeps an infrastructure problem
    from being reported as an API contract failure.

    Only gateway statuses and transport errors are retried. A 4xx or a 5xx
    raised by the application itself is returned immediately, so genuine
    failures still surface on the first attempt.
    """
    kwargs.setdefault("timeout", DEFAULT_TIMEOUT)
    last_error = None
    for attempt in range(RETRIES):
        try:
            resp = fn(url, **kwargs)
        except requests.RequestException as exc:
            last_error = exc
        else:
            if resp.status_code not in GATEWAY_STATUSES:
                return resp
            last_error = None
        if attempt < RETRIES - 1:
            time.sleep(3)
    if last_error is not None:
        raise last_error
    return resp


def _authorize(session, token):
    """Send `token` on every request. A callable token is asked again per request.

    Django access tokens live 5 minutes, and an xdist API run is longer than that,
    so a session client holding one fixed token turns anonymous mid-run. A
    callable (see conftest `_token_source`) hands back a fresh one before expiry.
    The session header is kept current for code that copies it.
    """
    if not token:
        return
    if not callable(token):
        session.headers["Authorization"] = f"Bearer {token}"
        return

    def auth(request):
        stale = session.headers.get("Authorization")
        fresh = f"Bearer {token()}"
        session.headers["Authorization"] = fresh
        # A header the caller set on purpose (a forged or other user's token) wins.
        if request.headers.get("Authorization") in (None, stale):
            request.headers["Authorization"] = fresh
        return request

    session.headers["Authorization"] = f"Bearer {token()}"
    session.auth = auth


class APIClient:
    """
    Thin wrapper around requests.Session for REST API calls.
    All requests include the Authorization header when a token is provided.
    """

    def __init__(self, base_url: str, token=None):
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()
        self.session.headers.update({"Content-Type": "application/json"})
        _authorize(self.session, token)

    def get(self, path: str, **kwargs) -> requests.Response:
        return _request_with_retries(self.session.get, f"{self.base_url}{path}", **kwargs)

    def post(self, path: str, **kwargs) -> requests.Response:
        return _request_with_retries(self.session.post, f"{self.base_url}{path}", **kwargs)

    def patch(self, path: str, **kwargs) -> requests.Response:
        return _request_with_retries(self.session.patch, f"{self.base_url}{path}", **kwargs)

    def delete(self, path: str, **kwargs) -> requests.Response:
        return _request_with_retries(self.session.delete, f"{self.base_url}{path}", **kwargs)


class GraphQLClient:
    """
    Sends GraphQL queries and mutations to the Strawberry /api/graphql endpoint.
    Raises AssertionError if the response contains top-level 'errors'.
    """

    def __init__(self, base_url: str, token=None):
        self.endpoint = f"{base_url.rstrip('/')}/api/graphql"
        self.session = requests.Session()
        self.session.headers.update({"Content-Type": "application/json"})
        _authorize(self.session, token)

    def query(self, query: str, variables: dict | None = None) -> dict:
        """
        Execute a GraphQL query or mutation.
        Returns the 'data' dict on success.
        Raises AssertionError if the response contains GraphQL errors.
        """
        payload = {"query": query, "variables": variables or {}}
        response = _request_with_retries(self.session.post, self.endpoint, json=payload)
        response.raise_for_status()
        body = response.json()
        assert "errors" not in body, (
            f"GraphQL errors in response: {body['errors']}"
        )
        return body.get("data", {})


def download_status(url, timeout=10):
    """Status of a download link, fetched with GET.

    Downloads redirect to presigned S3 URLs, which are signed for GET only: a
    HEAD on them returns 403 even though a browser download works. The body is
    never read, the connection is closed straight after the headers.
    """
    resp = _request_with_retries(requests.get, url, allow_redirects=True, timeout=timeout, stream=True)
    resp.close()
    return resp.status_code
