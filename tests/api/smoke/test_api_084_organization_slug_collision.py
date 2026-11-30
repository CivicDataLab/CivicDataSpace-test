# tests/api/smoke/test_api_084_organization_slug_collision.py
#
# DataSpaceBackend#336: createOrganization/updateOrganization refuse a name
# whose slug collides with another organization's ("CivicDataLab!" next to
# "civicdatalab"), and a name with no letters or digits (slug would be
# empty), both as a normal GraphQL error message rather than the database's
# own IntegrityError text.
#
# UNVERIFIED -- fix applied but not re-executed, no credentials in this
# environment (no TEST_EMAIL_1/TEST_PASSWORD_1). Needs an authenticated run
# to confirm. Collection was checked (2 tests collect with no errors). The
# mutation shapes (createOrganization(input:), the OperationInfo/
# TypeOrganization payload union) are taken from this environment's live
# schema introspection, not executed against it.
#
# `_create` was fixed after the first CI run (DataSpaceBackend run
# 46345172683) showed both tests failing with
# `TypeError: 'NoneType' object is not subscriptable`. Confirmed by reading
# DataSpaceBackend PR#336's own diff: `create_organization` raises a plain
# `ValueError(name_error)` for both refusal cases, which GraphQL surfaces as
# a top-level error (`data: null`, `errors: [...]`) rather than through the
# OperationInfo union member (that union only catches Django's own
# ValidationError/IntegrityError via `handle_django_errors=True`, not a
# hand-raised ValueError). The two fixed messages from that PR -- "An
# organization with this or a very similar name already exists." and
# "Organization name must contain letters or numbers." -- still satisfy this
# file's existing lowercase substring assertions, so only `_create` needed
# to change, not the assertions.

import uuid

import pytest

from tests.api.publications import gql

pytestmark = [pytest.mark.api, pytest.mark.smoke]

CREATE = """
mutation($input: OrganizationInput!) {
  createOrganization(input: $input) {
    ... on TypeOrganization { id name slug }
    ... on OperationInfo { messages { field message } }
  }
}
"""


def _create(client, name):
    body = gql(client, CREATE, {"input": {
        "name": name, "description": "test-sync coverage for #336", "organizationTypes": "NGO",
    }})
    errors = body.get("errors")
    if errors:
        # A refused name comes back as a top-level GraphQL error (data: null),
        # not as the OperationInfo union member -- see the module docstring.
        # Normalize it to the same {"messages": [...]} shape the OperationInfo
        # branch would have, so the callers below don't need to know which
        # shape they got.
        message = " ".join(e.get("message", "") for e in errors)
        return {"messages": [{"field": None, "message": message}]}
    return body["data"]["createOrganization"]


@pytest.fixture
def owner(graphql_client_for):
    return graphql_client_for(1)


@pytest.fixture
def organization(owner):
    name = f"test-sync org {uuid.uuid4().hex[:8]}"
    result = _create(owner, name)
    assert "messages" not in result, f"createOrganization failed: {result}"
    return result


def test_name_whose_slug_is_already_taken_is_refused(owner, organization):
    # Different case/punctuation, same slug.
    colliding_name = organization["name"].upper() + "!!!"
    result = _create(owner, colliding_name)
    assert "messages" in result, f"a name colliding with an existing org's slug was accepted: {result}"
    message = " ".join(m["message"] for m in result["messages"]).lower()
    assert "already exists" in message, result["messages"]


def test_name_with_no_letters_or_digits_is_refused(owner):
    result = _create(owner, "!!! --- !!!")
    assert "messages" in result, f"a symbols-only name (empty slug) was accepted: {result}"
    message = " ".join(m["message"] for m in result["messages"]).lower()
    assert "letters or numbers" in message, result["messages"]
