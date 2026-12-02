# tests/api/usecase_links.py
#
# Shared setup for the use case link tests (test_api_088-090): the owner is
# account 2, writing in its own org "test org 2" (DEDICATED_ORG_BY_ACCOUNT in
# conftest.py); account 3 has no role there and is the outsider. Both are
# ProviderAPI clients, which renew the five-minute token: an expired token is
# answered as anonymous, and would make a refusal pass for the wrong reason.

import os
import uuid

import pytest

from utils.provider_api import ProviderAPI

OWNER, OUTSIDER = 2, 3
ORG = "test org 2"

CREATE = """mutation($d: UseCaseInput!){ createUseCase(data:$d){
  id title status publicId urlSlug user { id } organization { id } } }"""
DELETE = "mutation($id: String!){ deleteUseCase(useCaseId:$id) }"
ME = "{ me { id organizationMemberships { organization { id name } } } }"


def account(n):
    email, password = os.getenv(f"TEST_EMAIL_{n}"), os.getenv(f"TEST_PASSWORD_{n}")
    if not (os.getenv("API_BASE_URL") and email and password):
        pytest.skip(f"API_BASE_URL / TEST_EMAIL_{n} / TEST_PASSWORD_{n} not set")
    api = ProviderAPI(email, password)
    me = api.gql(ME)["data"]["me"]
    api.user_id = str(me["id"])
    api.org_ids = {m["organization"]["name"]: str(m["organization"]["id"]) for m in me["organizationMemberships"]}
    return api


def accounts():
    """(owner, outsider, org id), after checking the outsider really has no role in the org."""
    owner, outsider = account(OWNER), account(OUTSIDER)
    org = owner.org_ids.get(ORG)
    if not org:
        pytest.skip(f"account {OWNER} is not a member of {ORG!r} on this environment")
    assert outsider.user_id != owner.user_id, f"accounts {OWNER} and {OUTSIDER} are the same user ({owner.user_id})"
    assert org not in outsider.org_ids.values(), (
        f"account {OUTSIDER} (user {outsider.user_id}) is a member of {ORG!r} ({org}), so it is no outsider")
    return owner, outsider, org


def new_title():
    return f"zz-auto-uc-{uuid.uuid4().hex[:8]}"


def create(api, org, title, **fields):
    """createUseCase in `org` (the organization header). Returns the whole body."""
    data = {"title": title, "publicId": "", "user": {"set": api.user_id}, **fields}
    return api.gql(CREATE, {"d": data}, org)


def delete(*apis, use_case_id):
    """Delete as the first account that may; fails the test if none could."""
    errors = []
    for api in apis:
        body = api.gql(DELETE, {"id": str(use_case_id)})
        if not body.get("errors") and body["data"]["deleteUseCase"] is True:
            return
        errors.append(body)
    raise AssertionError(f"use case {use_case_id} was not deleted from dev: {errors}")


def payload(body, field):
    """The mutation result, failing when it was refused in either shape."""
    assert not body.get("errors"), f"{field} failed: {body['errors']}"
    result = body["data"][field]
    assert result.get("__typename") != "OperationInfo", f"{field} refused: {result}"
    return result


def refused(body, field):
    """Whether a mutation was refused: a top-level error, an OperationInfo, or success false."""
    result = (body.get("data") or {}).get(field)
    return bool(body.get("errors")) or not result or (
        result.get("__typename") == "OperationInfo" or result.get("success") is False)
