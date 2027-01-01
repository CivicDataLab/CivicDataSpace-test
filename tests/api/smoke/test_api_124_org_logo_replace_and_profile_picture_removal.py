# tests/api/smoke/test_api_124_org_logo_replace_and_profile_picture_removal.py
#
# DataSpaceBackend#382, two bugs behind DataSpaceFrontend#578:
# - Replacing an organization logo failed for a user with activity tracking on:
#   `updateOrganization` copied the uploaded file into the activity record's JSON
#   column ("Object of type InMemoryUploadedFile is not JSON serializable").
#   Every test account has tracking off, which hides the bug, so the test turns it
#   on for account 4 through /auth/user/consent/ and restores it afterwards.
# - `updateUser` ignored `profilePicture: null`, so a picture could not be removed.
#
# Account 4 is admin of test_org_4 (tests/api/collaborative_links.py). The logo and
# the profile picture it starts with are downloaded first and uploaded back at teardown.

import json
import uuid
from pathlib import Path

import pytest
import requests

from tests.api import collaborative_links as links

pytestmark = [pytest.mark.api, pytest.mark.smoke,
              pytest.mark.xdist_group("activity-tracking")]

DATA = Path(__file__).parents[2] / "data"
UPDATE_ORG = ("mutation($input: OrganizationInputPartial!){ updateOrganization(input: $input){ __typename "
              "... on TypeOrganization { logo { name } } ... on OperationInfo { messages { message } } } }")
UPLOAD = "mutation($i: CreateFileResourceInput!){ createFileResources(fileResourceInput:$i){ id } }"
UPDATE_USER = "mutation($input: UpdateUserInput!){ updateUser(input: $input){ profilePicture { name } } }"
ME = "{ me { bio profilePicture { name url } organizationMemberships { organization { id name logo { name url } } } } }"


@pytest.fixture(scope="module")
def owner():
    return links.account(links.OWNER)


def me(owner):
    body = owner.gql(ME)
    assert not body.get("errors"), f"reading account {links.OWNER} failed: {body['errors']}"
    return body["data"]["me"]


def org_of(owner):
    org = next((m["organization"] for m in me(owner)["organizationMemberships"]
                if m["organization"]["name"] == links.ORG), None)
    if not org:
        pytest.skip(f"account {links.OWNER} is not a member of {links.ORG!r} on this environment")
    return org


def multipart(owner, query, variables, path, name, content, org=None):
    """One file at `path` (graphql-multipart-request-spec); returns the whole body."""
    owner.gql("{ me { id } }")  # renews the token before the raw request
    resp = owner.client.session.post(
        owner.client.endpoint,
        data={"operations": json.dumps({"query": query, "variables": variables}), "map": json.dumps({"0": [path]})},
        files={"0": (name, content, "image/png")},
        headers={"Content-Type": None, **({"organization": org} if org else {})},  # requests sets the boundary
        timeout=120,
    )
    resp.raise_for_status()
    return resp.json()


def tracking(owner, enabled=None):
    """Read, or set, the caller's activity-tracking consent."""
    owner.gql("{ me { id } }")
    url = f"{owner._base}/auth/user/consent/"
    resp = (owner.client.session.get(url, timeout=30) if enabled is None
            else owner.client.session.put(url, json={"activity_tracking_enabled": enabled}, timeout=30))
    assert resp.ok, f"/auth/user/consent/ answered {resp.status_code}: {resp.text[:200]}"
    return resp.json()["activity_tracking_enabled"]


def original(image):
    """(file name, bytes) of the image the account starts with, to upload back afterwards."""
    if not image:
        return None
    resp = requests.get(image["url"], timeout=60)
    assert resp.ok, f"could not download {image['url']} to restore it later: {resp.status_code}"
    return image["name"].rsplit("/", 1)[-1], resp.content


@pytest.fixture
def tracked_org(owner):
    """test_org_4 and its slug, with tracking on for account 4; logo and consent restored afterwards."""
    org, slug = org_of(owner), owner.org_slug(links.ORG)
    was_tracking, logo = tracking(owner), original(org["logo"])
    assert tracking(owner, True) is True, f"account {links.OWNER}: activity tracking did not switch on"
    try:
        yield org, slug
    finally:
        tracking(owner, was_tracking)
        if logo:
            body = multipart(owner, UPDATE_ORG, {"input": {"id": org["id"], "logo": None}},
                             "variables.input.logo", *logo, org=slug)
            assert not body.get("errors"), f"{links.ORG}: could not restore the logo: {body['errors']}"


@pytest.fixture
def picture(owner):
    """Account 4 with a profile picture; the one it started with is uploaded back afterwards."""
    start = original(me(owner)["profilePicture"])
    if not start:
        body = multipart(owner, UPDATE_USER, {"input": {"profilePicture": None}}, "variables.input.profilePicture",
                         "sample_profile_image.png", (DATA / "sample_profile_image.png").read_bytes())
        assert not body.get("errors"), f"uploading a profile picture failed: {body['errors']}"
    assert me(owner)["profilePicture"], f"account {links.OWNER} has no profile picture to remove"
    yield
    if start:
        body = multipart(owner, UPDATE_USER, {"input": {"profilePicture": None}},
                         "variables.input.profilePicture", *start)
        assert not body.get("errors"), f"could not restore account {links.OWNER}'s profile picture: {body['errors']}"


def test_api_124a_replacing_an_org_logo_with_activity_tracking_on(owner, tracked_org):
    org, slug = tracked_org
    assert tracking(owner) is True, "activity tracking is off, so this would not reach the bug"
    # The dashboard sends the organization type along with the new logo
    body = multipart(owner, UPDATE_ORG, {"input": {"id": org["id"], "organizationTypes": "NGO", "logo": None}},
                     "variables.input.logo", "sample_logo.png", (DATA / "sample_logo.png").read_bytes(), org=slug)
    assert not body.get("errors"), f"{links.ORG}: replacing the logo with tracking on failed: {body['errors']}"
    result = body["data"]["updateOrganization"]
    assert result["__typename"] == "TypeOrganization", f"{links.ORG}: replacing the logo was refused: {result}"
    stored = org_of(owner)["logo"]
    assert stored and stored["name"] != (org["logo"] or {}).get("name"), (
        f"{links.ORG}: logo was not replaced: was {org['logo']}, now {stored}")


def test_api_124b_null_removes_the_profile_picture(owner, picture):
    body = owner.gql(UPDATE_USER, {"input": {"profilePicture": None}})
    assert not body.get("errors"), f"updateUser with profilePicture null failed: {body['errors']}"
    stored = me(owner)["profilePicture"]
    assert stored is None, f"account {links.OWNER}: profile picture sent as null is still stored: {stored}"


def test_api_124c_leaving_the_profile_picture_out_keeps_it(owner, picture):
    bio = me(owner)["bio"]
    body = owner.gql(UPDATE_USER, {"input": {"bio": bio or ""}})
    assert not body.get("errors"), f"updateUser without profilePicture failed: {body['errors']}"
    assert me(owner)["profilePicture"], f"account {links.OWNER}: profile picture left out of the update was removed"


def test_api_124d_collaborative_can_be_made_with_activity_tracking_on(owner, tracked_org):
    """Collaborative is missing from the backend's activity registry, so recording the creation fails the request.

    The refused request still stores an empty draft, whose id it does not return: it stays on dev."""
    body = owner.gql("mutation{ addCollaborative { __typename ... on TypeCollaborative { id } } }", None, tracked_org[1])
    assert not body.get("errors"), f"creating a collaborative with tracking on failed: {body['errors']}"
    tracking(owner, False)  # deleting is recorded too
    links.remove(owner, "collaborative", body["data"]["addCollaborative"]["id"], links.ORG)


def test_api_124e_dataset_file_can_be_uploaded_with_activity_tracking_on(owner, tracked_org):
    """Uploading a file to a dataset is recorded with the list of new files as the record, which fails the request."""
    tracking(owner, False)  # so only the upload is recorded
    dataset = owner.create_draft("dataset", f"zz-auto-tracked-{uuid.uuid4().hex[:8]}", links.ORG)
    try:
        assert tracking(owner, True) is True, "activity tracking did not switch on"
        body = multipart(owner, UPLOAD, {"i": {"dataset": dataset, "files": [None]}}, "variables.i.files.0",
                         "zz-auto-tracked.csv", b"state,value\nAssam,1\n", org=tracked_org[1])
        assert not body.get("errors"), f"uploading a file to dataset {dataset} with tracking on failed: {body['errors']}"
    finally:
        tracking(owner, False)  # deleting is recorded too
        error = owner.delete("dataset", dataset, links.ORG)
        assert error is None, f"could not delete dataset {dataset} from dev: {error}"
