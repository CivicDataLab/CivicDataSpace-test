# tests/api/smoke/test_api_183_aimodel_versions_by_role.py
#
# Versions and access methods of an organisation's draft AI model (aimodels/edit/<id>/versions),
# by role. A viewer is refused every change; an editor may add, edit, publish and set primary
# but not delete (roles as seeded: editor has no delete). Accounts and roles as in api_056.
# The org's admin builds one draft per organisation and deletes it at teardown.

import uuid

import pytest

from tests.api.smoke.test_api_056_org_role_matrix import ROLES, accounts  # noqa: F401 (fixture)

pytestmark = [pytest.mark.api, pytest.mark.smoke]

R = "success errors { nonFieldErrors } data { id }"
RB = "success errors { nonFieldErrors } data"
READ = ("query($m: Int!){ getAiModel(modelId:$m){ versions { id version versionNotes status isLatest "
        "providers { id isPrimary apiEndpointUrl } } } }")
NEW_VERSION = "mutation($i: CreateAIModelVersionInput!){ createAiModelVersion(input:$i){ %s } }" % R
NEW_PROVIDER = "mutation($i: CreateVersionProviderInput!){ createVersionProvider(input:$i){ %s } }" % R
PROVIDER = {"provider": "CUSTOM", "apiAuthType": "NONE", "apiEndpointUrl": "https://example.org/zz-auto"}
OPS = {  # name -> (mutation, variables from the draft's ids, allowed for an editor)
    "createAiModelVersion": (NEW_VERSION, lambda p: {"i": {"modelId": p["model"], "version": f"9.{uuid.uuid4().int % 1000}"}}, True),
    "updateAiModelVersion": ("mutation($i: UpdateAIModelVersionInput!){ updateAiModelVersion(input:$i){ %s } }" % R,
                             lambda p: {"i": {"id": p["v1"], "versionNotes": f"zz-{uuid.uuid4().hex[:6]}"}}, True),
    "publishAiModelVersion": ("mutation($v: Int!){ publishAiModelVersion(versionId:$v){ %s } }" % R, lambda p: {"v": p["v1"]}, True),
    "createVersionProvider": (NEW_PROVIDER, lambda p: {"i": {"versionId": p["v1"], "isPrimary": False, **PROVIDER}}, True),
    "updateVersionProvider": ("mutation($i: UpdateVersionProviderInput!){ updateVersionProvider(input:$i){ %s } }" % R,
                              lambda p: {"i": {"id": p["b"], "apiEndpointUrl": f"https://example.org/zz-{uuid.uuid4().hex[:6]}"}}, True),
    "setPrimaryProvider": ("mutation($p: Int!){ setPrimaryProvider(providerId:$p){ %s } }" % R, lambda p: {"p": p["b"]}, True),
    "deleteVersionProvider": ("mutation($p: Int!){ deleteVersionProvider(providerId:$p){ %s } }" % RB, lambda p: {"p": p["a"]}, False),
    "deleteAiModelVersion": ("mutation($v: Int!){ deleteAiModelVersion(versionId:$v){ %s } }" % RB, lambda p: {"v": p["v1"]}, False),
}


def _ok(body, name):
    assert "errors" not in body and body["data"][name]["success"], f"{name} failed for the admin: {body}"
    return body["data"][name]["data"]["id"]


@pytest.fixture(scope="module")
def drafts(accounts):
    """{role: ids} of one draft model per role's organisation: version v1 with providers a (primary) and b."""
    made = {}
    try:
        for role in ("viewer", "editor"):
            _, org, admin_slot = ROLES[role]
            admin = accounts[admin_slot]
            model = int(admin.create_draft("aimodel", f"zz-auto-ver-{uuid.uuid4().hex[:8]}", org))
            made[role] = {"model": model}
            v1 = _ok(admin.gql(NEW_VERSION, {"i": {"modelId": model, "version": "1.0"}}), "createAiModelVersion")
            made[role].update(v1=v1, **{k: _ok(admin.gql(NEW_PROVIDER, {"i": {"versionId": v1, "isPrimary": k == "a", **PROVIDER}}),
                                                "createVersionProvider") for k in ("a", "b")})
        yield made
    finally:
        for role, ids in made.items():
            _, org, admin_slot = ROLES[role]
            accounts[admin_slot].delete("aimodel", ids["model"], org)


@pytest.mark.parametrize("op", OPS)
@pytest.mark.parametrize("role", ["viewer", "editor"])
def test_api_183_version_and_provider_changes_follow_the_role(accounts, drafts, role, op):
    slot, org, admin_slot = ROLES[role]
    caller, admin, ids = accounts[slot], accounts[admin_slot], drafts[role]
    mutation, variables, editor_may = OPS[op]
    allowed = role == "editor" and editor_may
    before = admin.gql(READ, {"m": ids["model"]})["data"]["getAiModel"]
    body = caller.gql(mutation, variables(ids))
    assert "errors" not in body, f"{op} by account {slot} ({role} of {org}): GraphQL errors {body['errors']}"
    result = body["data"][op]
    after = admin.gql(READ, {"m": ids["model"]})["data"]["getAiModel"]
    who = f"account {slot} ({role} of {org})"
    if allowed:
        assert result["success"], f"{who} could not {op} on model {ids['model']}: {result['errors']}"
        assert after != before, f"{op} by {who} reported success but model {ids['model']} is unchanged"
    else:
        messages = " ".join((result["errors"] or {}).get("nonFieldErrors") or [])
        assert not result["success"] and "permission" in messages, f"{who} was not refused {op} on model {ids['model']}: {result}"
        assert after == before, f"{op} by {who} was refused but changed model {ids['model']}: {before} -> {after}"
