# tests/api/smoke/test_api_121_search_by_email_permission.py
#
# GET /api/users/search-by-email/ answers only a caller who can change at least
# one organisation (admin or editor) — DataSpaceBackend#381. Before, any signed-in
# account, with no role anywhere, could call it. Anonymous access is unchanged and
# already covered by test_api_105a_signed_in_routes_refuse_anonymous; not repeated
# here.
#
# Accounts are picked at runtime via userPermissions rather than hardcoded, since
# which TEST_EMAIL_<n> slot is privileged can change with the seeded data:
#   - "privileged": has an org where roleName is admin or editor.
#   - "unprivileged": signed in, but no such org.
#
# test_api_121b ran green against dev with the account(s) available to this
# routine, and red when the assertion was flipped to 403 (account 1 got 200).
#
# test_api_121a is UNVERIFIED: no account configured in this run lacks an
# admin/editor role on every organisation, so the negative (403) case never
# executed — it only SKIPPED. A human must confirm it with an account that
# holds no privileged role anywhere, or add one to the test credentials.

import os
import uuid

import pytest

from tests.api.client import APIClient

pytestmark = [pytest.mark.api, pytest.mark.smoke]

PRIVILEGED_ROLES = {"admin", "editor"}
CANDIDATE_SLOTS = (1, 2, 3, 4, 5)


def rest_for(graphql_client_for, api_base_url, n):
    client = APIClient(api_base_url)
    client.session.headers["Authorization"] = graphql_client_for(n).session.headers["Authorization"]
    return client


def _is_privileged(graphql_client_for, n):
    perms = graphql_client_for(n).query(
        "{ userPermissions { organizations { roleName } } }"
    )["userPermissions"]["organizations"]
    return any(o["roleName"] in PRIVILEGED_ROLES for o in perms)


def _find_account(graphql_client_for, privileged):
    for n in CANDIDATE_SLOTS:
        if not os.getenv(f"TEST_EMAIL_{n}"):
            continue
        if _is_privileged(graphql_client_for, n) == privileged:
            return n
    kind = "privileged (admin/editor of some org)" if privileged else "unprivileged (no admin/editor role anywhere)"
    pytest.skip(f"no configured test account is {kind} on this environment")


def test_api_121a_unprivileged_signed_in_caller_refused(graphql_client_for, api_base_url):
    n = _find_account(graphql_client_for, privileged=False)
    client = rest_for(graphql_client_for, api_base_url, n)
    resp = client.get(f"/api/users/search-by-email/?email=nobody-{uuid.uuid4()}@example.invalid")
    assert resp.status_code == 403, (
        f"account {n} (no admin/editor role anywhere) got {resp.status_code}, expected 403"
    )
    assert "error" in resp.json(), f"account {n}: 403 body missing 'error' key: {resp.json()}"


def test_api_121b_privileged_signed_in_caller_still_allowed(graphql_client_for, api_base_url):
    n = _find_account(graphql_client_for, privileged=True)
    client = rest_for(graphql_client_for, api_base_url, n)
    resp = client.get(f"/api/users/search-by-email/?email=nobody-{uuid.uuid4()}@example.invalid")
    assert resp.status_code == 200, (
        f"account {n} (admin/editor of some org) got {resp.status_code}, expected 200"
    )
    body = resp.json()
    assert body.get("found") is False, f"account {n}: expected found=false for a made-up address, got {body}"
