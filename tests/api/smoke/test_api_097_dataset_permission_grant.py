# tests/api/smoke/test_api_097_dataset_permission_grant.py
#
# assignDatasetPermission: who may share a draft dataset with another person,
# and what that person can then do with it.
#
# The owner (account 5, admin of its organization) builds a draft dataset with
# one few-row CSV; it is deleted at teardown, and with it every grant on it.
# The grantee is account 3, which has no role in that organization: before a
# grant it sees nothing; with "editor" it sees and changes the draft; with
# "viewer" it sees but cannot change it. Neither the grantee nor an anonymous
# caller can hand out grants themselves.
#
# The tests run in file order: the first one needs the dataset before any grant.
# Not `readonly`: it writes.

import pytest

from tests.api.aimodel_files import ORG, OUTSIDER, OWNER, account, anonymous, data, delete, run, unique_name, upload

pytestmark = [pytest.mark.api, pytest.mark.smoke]

ASSIGN = "mutation($i: AssignDatasetPermissionInput!){ assignDatasetPermission(input:$i){ success message } }"
UPLOAD = "mutation($i: CreateFileResourceInput!){ createFileResources(fileResourceInput:$i){ id } }"
ADD_FILE = ("mutation($i: CreateEmptyFileResourceInput!){ createFileResource(fileResourceInput:$i){ "
            "__typename ... on TypeResource { id } } }")
FILES = "query($d: UUID!){ datasetResources(datasetId:$d){ id } }"


@pytest.fixture(scope="module")
def owner():
    return account(OWNER)


@pytest.fixture(scope="module")
def grantee():
    api = account(OUTSIDER)
    api.user_id = data(api.gql("{ me { id } }"), "me", f"account {OUTSIDER}")["id"]
    return api


@pytest.fixture(scope="module")
def roles(owner):
    return {r["name"]: r["id"] for r in data(owner.gql("{ roles { id name } }"), "roles", "the role list")}


@pytest.fixture(scope="module")
def draft(owner, grantee):
    """{"dataset", "file"}: a draft dataset in the owner's organization with one file."""
    ids = {"dataset": owner.create_draft("dataset", unique_name(), ORG)}
    try:
        body = upload(owner, UPLOAD, {"i": {"dataset": ids["dataset"], "files": [None]}}, "variables.i.files.0",
                      f"{unique_name()}.csv")
        ids["file"] = data(body, "createFileResources", f"dataset {ids['dataset']}")[0]["id"]
        yield ids
    finally:
        delete(owner, "dataset", ids["dataset"])
        left = _grant(grantee, ids["dataset"])
        assert left is None, f"account {OUTSIDER} still holds {left!r} on deleted dataset {ids['dataset']}"


def _grant(grantee, dataset):
    """The grantee's role name on `dataset`, or None."""
    grants = data(grantee.gql("{ userPermissions { datasets { datasetId roleName } } }"), "userPermissions", f"account {OUTSIDER}")["datasets"]
    return next((g["roleName"] for g in grants if g["datasetId"] == dataset), None)


def _assign(caller, user_id, dataset, role_id):
    return run(caller, ASSIGN, {"i": {"userId": user_id, "datasetId": dataset, "roleId": role_id}})


def _granted(owner, grantee, draft, roles, role):
    result = data(_assign(owner, grantee.user_id, draft["dataset"], roles[role]), "assignDatasetPermission", f"dataset {draft['dataset']}")
    assert result["success"], f"the owner could not give account {OUTSIDER} {role} on dataset {draft['dataset']}: {result}"
    got = _grant(grantee, draft["dataset"])
    assert got == role, f"after granting {role}, account {OUTSIDER} holds {got!r} on dataset {draft['dataset']}"


def _sees(grantee, draft):
    return draft["file"] in [r["id"] for r in data(grantee.gql(FILES, {"d": draft["dataset"]}), "datasetResources", f"dataset {draft['dataset']}")]


def _add_file(grantee, draft):
    """The new resource's id, or the error messages when the grantee is refused."""
    body = grantee.gql(ADD_FILE, {"i": {"dataset": draft["dataset"]}})
    if body.get("errors"):
        return " ".join(e["message"] for e in body["errors"])
    return data(body, "createFileResource", f"dataset {draft['dataset']}")["id"]


def _refused(body):
    result = (body.get("data") or {}).get("assignDatasetPermission")
    return bool(body.get("errors")) or not (result or {}).get("success")


def test_outsider_has_no_access_before_a_grant(grantee, draft):
    dataset = draft["dataset"]
    assert _grant(grantee, dataset) is None, f"account {OUTSIDER} already holds a grant on new dataset {dataset}"
    assert not _sees(grantee, draft), f"account {OUTSIDER} sees the files of draft dataset {dataset} without a grant"
    added = _add_file(grantee, draft)
    assert "permission" in added, f"account {OUTSIDER} added resource {added} to draft dataset {dataset} without a grant"


@pytest.mark.parametrize("who", ["outsider", "anonymous"])
def test_others_cannot_grant(grantee, draft, roles, who):
    dataset = draft["dataset"]
    before = _grant(grantee, dataset)
    body = _assign(grantee if who == "outsider" else anonymous(), grantee.user_id, dataset, roles["owner"])
    assert _refused(body), f"{who} gave account {OUTSIDER} owner on dataset {dataset} in {ORG}: {body}"
    after = _grant(grantee, dataset)
    assert after == before, f"{who}'s refused grant still changed account {OUTSIDER}'s role on {dataset}: {before} -> {after}"


def test_editor_grant_lets_the_grantee_change_the_draft(owner, grantee, draft, roles):
    _granted(owner, grantee, draft, roles, "editor")
    assert _sees(grantee, draft), f"editor account {OUTSIDER} cannot see the files of draft dataset {draft['dataset']}"
    added = _add_file(grantee, draft)
    listed = [r["id"] for r in data(owner.gql(FILES, {"d": draft["dataset"]}), "datasetResources", f"dataset {draft['dataset']}")]
    assert added in listed, f"editor account {OUTSIDER} could not add a file to draft dataset {draft['dataset']}: {added}"


def test_viewer_grant_lets_the_grantee_see_but_not_change(owner, grantee, draft, roles):
    _granted(owner, grantee, draft, roles, "viewer")
    assert _sees(grantee, draft), f"viewer account {OUTSIDER} cannot see the files of draft dataset {draft['dataset']}"
    before = data(owner.gql(FILES, {"d": draft["dataset"]}), "datasetResources", f"dataset {draft['dataset']}")
    added = _add_file(grantee, draft)
    assert "permission" in added, f"viewer account {OUTSIDER} added resource {added} to draft dataset {draft['dataset']}"
    after = data(owner.gql(FILES, {"d": draft["dataset"]}), "datasetResources", f"dataset {draft['dataset']}")
    assert after == before, f"a viewer's refused add still changed dataset {draft['dataset']}: {before} -> {after}"


def test_grantee_cannot_raise_its_own_grant(owner, grantee, draft, roles):
    _granted(owner, grantee, draft, roles, "viewer")
    body = _assign(grantee, grantee.user_id, draft["dataset"], roles["owner"])
    assert _refused(body), f"viewer account {OUTSIDER} made itself owner of dataset {draft['dataset']}: {body}"
    got = _grant(grantee, draft["dataset"])
    assert got == "viewer", f"account {OUTSIDER}'s refused self-grant changed its role on {draft['dataset']} to {got!r}"
