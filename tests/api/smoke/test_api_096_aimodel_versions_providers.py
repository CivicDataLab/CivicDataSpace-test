# tests/api/smoke/test_api_096_aimodel_versions_providers.py
#
# AI model versions and providers: publishAiModelVersion, deleteAiModelVersion,
# setPrimaryProvider and deleteVersionProvider. Each change reads back through
# getAiModel, and someone with no role in the model's organization cannot make
# any of them, nor create or edit a version or provider.
#
# The owner (account 5) builds a draft model in its organization with two
# versions and two providers (pointing at example.org); it is deleted at
# teardown. Publishing a version does not publish the model, which stays a
# draft throughout. Not `readonly`: it writes.

import pytest

from tests.api.aimodel_files import (ORG, OUTSIDER, OWNER, account, anonymous, data, delete, ok, run,
                                     unique_name)

pytestmark = [pytest.mark.api, pytest.mark.smoke]

READ = ("query($m: Int!){ getAiModel(modelId:$m){ id status versions { id version status isLatest publishedAt "
        "providers { id isPrimary apiEndpointUrl } primaryProvider { id } } } }")
RESULT = "success errors { nonFieldErrors } data { id }"
NEW_VERSION = "mutation($i: CreateAIModelVersionInput!){ createAiModelVersion(input:$i){ %s } }" % RESULT
NEW_PROVIDER = "mutation($i: CreateVersionProviderInput!){ createVersionProvider(input:$i){ %s } }" % RESULT
PUBLISH = "mutation($v: Int!){ publishAiModelVersion(versionId:$v){ %s } }" % RESULT
DELETE_VERSION = "mutation($v: Int!){ deleteAiModelVersion(versionId:$v){ success errors { nonFieldErrors } data } }"
SET_PRIMARY = "mutation($p: Int!){ setPrimaryProvider(providerId:$p){ %s } }" % RESULT
DELETE_PROVIDER = "mutation($p: Int!){ deleteVersionProvider(providerId:$p){ success errors { nonFieldErrors } data } }"
UPDATE_VERSION = "mutation($i: UpdateAIModelVersionInput!){ updateAiModelVersion(input:$i){ %s } }" % RESULT
UPDATE_PROVIDER = "mutation($i: UpdateVersionProviderInput!){ updateVersionProvider(input:$i){ %s } }" % RESULT


@pytest.fixture(scope="module")
def owner():
    return account(OWNER)


@pytest.fixture(scope="module")
def parts(owner):
    """{"model", "v1", "v2", "a", "b"}: v2 is the latest version; v1 has providers a (primary) and b."""
    ids = {"model": int(owner.create_draft("aimodel", unique_name(), ORG))}
    try:
        for label in ("v1", "v2"):
            ids[label] = _version(owner, ids["model"], label[1:] + ".0")
        ids["a"] = _provider(owner, ids["v1"], True)
        ids["b"] = _provider(owner, ids["v1"], False)
        yield ids
    finally:
        delete(owner, "aimodel", ids["model"])


def _version(owner, model_id, label, **fields):
    return ok(owner.gql(NEW_VERSION, {"i": {"modelId": model_id, "version": label, **fields}}), "createAiModelVersion", f"model {model_id}")["id"]


def _provider(owner, version_id, primary):
    return ok(owner.gql(NEW_PROVIDER, {"i": {"versionId": version_id, "provider": "CUSTOM", "apiAuthType": "NONE", "isPrimary": primary,
                                            "apiEndpointUrl": "https://example.org/v1"}}), "createVersionProvider", f"version {version_id}")["id"]


def _read(caller, model_id):
    return data(run(caller, READ, {"m": model_id}), "getAiModel", f"model {model_id}")


def _versions(owner, model_id):
    return {v["id"]: v for v in _read(owner, model_id)["versions"]}


def test_published_version_is_the_active_latest(owner, parts):
    model_id, v1, v2 = parts["model"], parts["v1"], parts["v2"]
    status = _read(owner, model_id)["status"]
    ok(owner.gql(PUBLISH, {"v": v1}), "publishAiModelVersion", f"version {v1}")
    versions = _versions(owner, model_id)
    got = {k: versions[v1][k] for k in ("status", "isLatest")}
    assert got == {"status": "ACTIVE", "isLatest": True} and versions[v1]["publishedAt"], (
        f"published version {v1} of model {model_id} reads {versions[v1]}")
    assert not versions[v2]["isLatest"], f"version {v2} of model {model_id} is still latest after {v1} was published"
    assert _read(owner, model_id)["status"] == status, f"publishing version {v1} changed model {model_id}'s own status"
    assert _read(anonymous(), model_id) is None, f"publishing version {v1} made draft model {model_id} public"


def test_set_primary_provider_moves_the_primary(owner, parts):
    model_id = parts["model"]
    providers = _versions(owner, model_id)[parts["v1"]]["providers"]
    target = next(p["id"] for p in providers if not p["isPrimary"])
    ok(owner.gql(SET_PRIMARY, {"p": target}), "setPrimaryProvider", f"provider {target}")
    version = _versions(owner, model_id)[parts["v1"]]
    primaries = [p["id"] for p in version["providers"] if p["isPrimary"]]
    assert primaries == [target] and (version["primaryProvider"] or {}).get("id") == target, (
        f"after setPrimaryProvider({target}) version {parts['v1']} has primaries {primaries}, "
        f"primaryProvider {version['primaryProvider']}")


def test_deleted_provider_is_gone(owner, parts):
    doomed = _provider(owner, parts["v1"], False)
    ok(owner.gql(DELETE_PROVIDER, {"p": doomed}), "deleteVersionProvider", f"provider {doomed}")
    left = {p["id"] for p in _versions(owner, parts["model"])[parts["v1"]]["providers"]}
    assert doomed not in left, f"provider {doomed} is still on version {parts['v1']} after deleteVersionProvider"
    assert {parts["a"], parts["b"]} <= left, f"deleting provider {doomed} also removed others from version {parts['v1']}: {left}"


def test_deleted_version_is_gone(owner, parts):
    doomed = _version(owner, parts["model"], "9.0", isLatest=False)
    ok(owner.gql(DELETE_VERSION, {"v": doomed}), "deleteAiModelVersion", f"version {doomed}")
    left = set(_versions(owner, parts["model"]))
    assert doomed not in left, f"version {doomed} is still on model {parts['model']} after deleteAiModelVersion"
    assert {parts["v1"], parts["v2"]} <= left, f"deleting version {doomed} also removed others from model {parts['model']}: {left}"


@pytest.fixture(scope="module")
def outsider():
    return account(OUTSIDER)


WRITES = {
    "publishAiModelVersion": (PUBLISH, lambda p: {"v": p["v2"]}),
    "deleteAiModelVersion": (DELETE_VERSION, lambda p: {"v": p["v2"]}),
    "setPrimaryProvider": (SET_PRIMARY, lambda p: {"p": p["non_primary"]}),
    "deleteVersionProvider": (DELETE_PROVIDER, lambda p: {"p": p["a"]}),
    "createAiModelVersion": (NEW_VERSION, lambda p: {"i": {"modelId": p["model"], "version": "8.0"}}),
    "updateAiModelVersion": (UPDATE_VERSION, lambda p: {"i": {"id": p["v1"], "version": "8.1"}}),
    "createVersionProvider": (NEW_PROVIDER, lambda p: {"i": {"versionId": p["v1"], "provider": "CUSTOM", "apiAuthType": "NONE",
                                                             "isPrimary": False, "apiEndpointUrl": "https://example.org/zz-outsider"}}),
    "updateVersionProvider": (UPDATE_PROVIDER, lambda p: {"i": {"id": p["a"], "apiEndpointUrl": "https://example.org/zz-outsider"}}),
}


@pytest.mark.parametrize("name", WRITES)
def test_outsider_cannot_change_versions_or_providers(owner, outsider, parts, name):
    mutation, variables = WRITES[name]
    before = _read(owner, parts["model"])
    providers = next(v for v in before["versions"] if v["id"] == parts["v1"])["providers"]
    target = {**parts, "non_primary": next(p["id"] for p in providers if not p["isPrimary"])}
    result = data(outsider.gql(mutation, variables(target)), name, f"model {parts['model']}")
    messages = " ".join((result["errors"] or {}).get("nonFieldErrors") or [])
    assert not result["success"] and "permission" in messages, (
        f"{name} by account {OUTSIDER} (no role in {ORG}) on model {parts['model']} ({variables(target)}) was not "
        f"refused for lack of permission: {result}")
    after = _read(owner, parts["model"])
    assert after == before, f"{name} by an outsider was refused but changed model {parts['model']}: {before} -> {after}"
