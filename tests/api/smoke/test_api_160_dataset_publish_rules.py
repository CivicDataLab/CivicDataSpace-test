# tests/api/smoke/test_api_160_dataset_publish_rules.py
#
# What publishDataset / unPublishDataset enforce, beyond the UI's publish step:
#   - DataSpaceBackend#310: a draft missing a file, description, sector or tag is
#     refused with what is missing, and stays a draft (the license has a default,
#     so "choose a license" cannot be reached through the API).
#   - Only an org admin may publish or unpublish an organization's dataset: a
#     viewer and an outsider are refused both ways, and so is an editor, who
#     submits it for review (test_api_func_011). Until the backend with the
#     review flow is deployed, the creator, editors and editor grants may too.
#   - A published dataset is locked: updateDataset and addUpdateDatasetMetadata
#     are refused until it is unpublished, then the same save goes through.
# Accounts as in api_056: 4 admin of test_org_4 and editor of test_org_5, 5 admin
# of test_org_5 and viewer of test_org_4, 2 in neither. The admin creates each
# draft so the creator rule never answers for the role being tested. Every draft
# is zz-auto-named, unpublished before it is deleted. Not `readonly`: it writes.

import json

import pytest

from tests.api.aimodel_files import account, delete, unique_name
from tests.api.publish_ready import make_dataset_publishable
from tests.api.review import assert_refused, review_flow_live

pytestmark = [pytest.mark.api, pytest.mark.smoke]

PUBLISH = "mutation($d: UUID!){ publishDataset(datasetId:$d){ __typename } }"
UNPUBLISH = "mutation($d: UUID!){ unPublishDataset(datasetId:$d){ __typename } }"
READ = "query($d: UUID!){ getDataset(datasetId:$d){ status title description } }"
LOCKED_SAVES = {
    "updateDataset": "mutation($i: UpdateDatasetInput!){ updateDataset(updateDatasetInput:$i){ __typename } }",
    "addUpdateDatasetMetadata": ("mutation($i: UpdateMetadataInput!){ addUpdateDatasetMetadata(updateMetadataInput:$i)"
                                 "{ success errors { nonFieldErrors } } }"),
}
MISSING = ["add at least one resource", "add a description", "select at least one sector", "add at least one tag"]
ROLES = {"viewer": (5, "test_org_4"), "outsider": (2, "test_org_4"), "editor": (4, "test_org_5")}  # role -> (caller, org)
ADMINS = {"test_org_4": 4, "test_org_5": 5}

_accounts = {}


def _api(n):
    if n not in _accounts:
        _accounts[n] = account(n)
    return _accounts[n]


def _status(api, dataset_id):
    body = api.gql(READ, {"d": dataset_id})
    assert "errors" not in body, body["errors"]
    return body["data"]["getDataset"]


def _new(admin, org, publishable):
    dataset_id = admin.create_draft("dataset", unique_name(), org)
    if publishable:
        make_dataset_publishable(admin.client, dataset_id, tags=("zz-auto-c2",))
    return dataset_id


@pytest.fixture(scope="module")
def drafts():
    """org -> a publish-ready draft its admin made, created on first use."""
    made = {}

    def get(org):
        if org not in made:
            admin = _api(ADMINS[org])
            made[org] = (admin, _new(admin, org, publishable=True))
        return made[org]

    yield get
    for org, (admin, dataset_id) in made.items():
        admin.gql(UNPUBLISH, {"d": dataset_id})
        error = admin.delete("dataset", dataset_id, org)
        assert not error, error


def test_api_160a_incomplete_draft_is_refused_with_what_is_missing():
    admin = _api(4)
    dataset_id = _new(admin, "test_org_4", publishable=False)
    try:
        body = admin.gql(PUBLISH, {"d": dataset_id})
        text = json.dumps(body.get("errors"))
        assert "Cannot publish yet" in text, f"a bare draft was not refused: {body}"
        assert [m for m in MISSING if m not in text] == [], f"the refusal does not name everything missing: {text}"
        assert _status(admin, dataset_id)["status"] == "DRAFT"
        make_dataset_publishable(admin.client, dataset_id, tags=("zz-auto-c2",))
        body = admin.gql(PUBLISH, {"d": dataset_id})
        assert "errors" not in body, f"a complete draft was refused: {body['errors']}"
        assert _status(admin, dataset_id)["status"] == "PUBLISHED"
    finally:
        admin.gql(UNPUBLISH, {"d": dataset_id})
        error = admin.delete("dataset", dataset_id, "test_org_4")
        assert not error, error


@pytest.mark.parametrize("role", ROLES)
def test_api_160b_publish_and_unpublish_follow_the_org_role(drafts, role):
    caller_n, org = ROLES[role]
    admin, dataset_id = drafts(org)
    caller = _api(caller_n)
    try:
        body = caller.gql(PUBLISH, {"d": dataset_id})
        if role == "editor" and review_flow_live(caller):
            assert_refused(body, "publish by an org editor")
            assert _status(admin, dataset_id)["status"] == "DRAFT", "the refused editor's publish went through"
            assert "errors" not in admin.gql(PUBLISH, {"d": dataset_id})
            assert_refused(caller.gql(UNPUBLISH, {"d": dataset_id}), "unpublish by an org editor")
            assert _status(admin, dataset_id)["status"] == "PUBLISHED", "the refused editor's unpublish went through"
            return
        if role == "editor":
            assert "errors" not in body, f"an org editor could not publish: {body['errors']}"
            assert _status(admin, dataset_id)["status"] == "PUBLISHED"
            body = caller.gql(UNPUBLISH, {"d": dataset_id})
            assert "errors" not in body, f"an org editor could not unpublish: {body['errors']}"
            assert _status(admin, dataset_id)["status"] == "DRAFT"
            return
        assert_refused(body, f"publish by an org {role}", top_level=True)
        assert _status(admin, dataset_id)["status"] == "DRAFT", f"publish by an org {role} was refused but went through"
        assert "errors" not in admin.gql(PUBLISH, {"d": dataset_id})
        body = caller.gql(UNPUBLISH, {"d": dataset_id})
        assert_refused(body, f"unpublish by an org {role}", top_level=True)
        assert _status(admin, dataset_id)["status"] == "PUBLISHED", f"unpublish by an org {role} was refused but went through"
    finally:
        admin.gql(UNPUBLISH, {"d": dataset_id})


@pytest.mark.parametrize("name", LOCKED_SAVES)
def test_api_160c_published_dataset_is_locked_until_unpublished(drafts, name):
    admin, dataset_id = drafts("test_org_4")
    new = f"zz-auto-locked {unique_name()}"
    fields = {"title": new} if name == "updateDataset" else {"metadata": [], "description": new}
    save = lambda: admin.gql(LOCKED_SAVES[name], {"i": {"dataset": dataset_id, **fields}})
    try:
        assert "errors" not in admin.gql(PUBLISH, {"d": dataset_id})
        before = _status(admin, dataset_id)
        assert before["status"] == "PUBLISHED"
        body = save()
        assert "not in draft status" in json.dumps(body), f"{name} on a published dataset was not refused: {body}"
        assert _status(admin, dataset_id) == before, f"{name} was refused but changed the published dataset"
        assert "errors" not in admin.gql(UNPUBLISH, {"d": dataset_id})
        body = save()
        assert "errors" not in body and "not in draft status" not in json.dumps(body), f"{name} after unpublish: {body}"
        assert new in _status(admin, dataset_id).values(), f"{name} after unpublish did not save"
    finally:
        admin.gql(UNPUBLISH, {"d": dataset_id})
