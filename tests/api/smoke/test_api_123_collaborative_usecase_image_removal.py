# tests/api/smoke/test_api_123_collaborative_usecase_image_removal.py
#
# DataSpaceBackend#385: `updateCollaborative` and `updateUseCase` treat an image
# sent as null as "remove it", and an image left out as "keep it". Before, null
# was ignored, so Remove on a collaborative logo / cover image or a use case logo
# saved nothing and the old image came back on reload.
#
# Each test uploads the images to a fresh draft owned by account 4 in test_org_4
# (tests/api/collaborative_links.py), changes it, and reads it back with a
# separate query, as a reload would. The drafts are deleted afterwards.

import json
from pathlib import Path

import pytest

from tests.api import collaborative_links as links

pytestmark = [pytest.mark.api, pytest.mark.smoke]

PNG = (Path(__file__).parents[2] / "data" / "sample_logo.png").read_bytes()
UPDATE = {
    "collaborative": ("mutation($data: CollaborativeInputPartial!){ "
                      "updateCollaborative(data: $data){ id } }"),
    "usecase": "mutation($data: UseCaseInputPartial!){ updateUseCase(data: $data){ id } }",
}
READ = {
    "collaborative": "query($id: ID!){ collaborative(pk: $id){ title logo { name } coverImage { name } } }",
    "usecase": "query($id: ID!){ useCase(pk: $id){ title logo { name } } }",
}
FIELD = {"collaborative": "collaborative", "usecase": "useCase"}


@pytest.fixture(scope="module")
def owner():
    return links.account(links.OWNER)


def upload(owner, kind, record_id, image):
    """Store sample_logo.png as `image` through the multipart form the dashboard sends."""
    owner.gql("{ me { id } }")  # renews the token before the raw multipart request
    operations = {"query": UPDATE[kind], "variables": {"data": {"id": str(record_id), image: None}}}
    resp = owner.client.session.post(
        owner.client.endpoint,
        data={"operations": json.dumps(operations), "map": json.dumps({"0": [f"variables.data.{image}"]})},
        files={"0": ("sample_logo.png", PNG, "image/png")},
        headers={"Content-Type": None},  # requests sets the multipart boundary
        timeout=120,
    )
    resp.raise_for_status()
    body = resp.json()
    assert not body.get("errors"), f"uploading {kind} {record_id} {image} failed: {body['errors']}"


def update(owner, kind, record_id, **fields):
    body = owner.gql(UPDATE[kind], {"data": {"id": str(record_id), **fields}})
    assert not body.get("errors"), f"updating {kind} {record_id} with {fields} failed: {body['errors']}"


def read(owner, kind, record_id):
    body = owner.gql(READ[kind], {"id": str(record_id)})
    assert not body.get("errors"), f"reading {kind} {record_id} failed: {body['errors']}"
    return body["data"][FIELD[kind]]


@pytest.fixture
def collaborative(owner):
    with links.collaborative(owner) as record_id:
        for image in ("logo", "coverImage"):
            upload(owner, "collaborative", record_id, image)
        stored = read(owner, "collaborative", record_id)
        assert stored["logo"] and stored["coverImage"], f"collaborative {record_id}: images did not store: {stored}"
        yield record_id


@pytest.fixture
def use_case(owner):
    with links.draft(owner, "usecase", links.ORG) as record_id:
        upload(owner, "usecase", record_id, "logo")
        assert read(owner, "usecase", record_id)["logo"], f"use case {record_id}: logo did not store"
        yield record_id


@pytest.mark.parametrize("image, other", [("logo", "coverImage"), ("coverImage", "logo")])
def test_api_123a_null_removes_only_that_collaborative_image(owner, collaborative, image, other):
    update(owner, "collaborative", collaborative, **{image: None})
    stored = read(owner, "collaborative", collaborative)
    assert stored[image] is None, f"collaborative {collaborative}: {image} sent as null is still stored: {stored}"
    assert stored[other], f"collaborative {collaborative}: removing {image} also removed {other}: {stored}"


def test_api_123b_leaving_collaborative_images_out_keeps_them(owner, collaborative):
    update(owner, "collaborative", collaborative, title=links.title("renamed"))
    stored = read(owner, "collaborative", collaborative)
    assert stored["title"].startswith("zz-auto-collab-renamed-"), f"collaborative {collaborative}: rename lost: {stored}"
    assert stored["logo"] and stored["coverImage"], (
        f"collaborative {collaborative}: images left out of the update were removed: {stored}")


def test_api_123c_null_removes_the_use_case_logo(owner, use_case):
    update(owner, "usecase", use_case, logo=None)
    stored = read(owner, "usecase", use_case)
    assert stored["logo"] is None, f"use case {use_case}: logo sent as null is still stored: {stored}"


def test_api_123d_leaving_the_use_case_logo_out_keeps_it(owner, use_case):
    update(owner, "usecase", use_case, title=links.title("renamed"))
    stored = read(owner, "usecase", use_case)
    assert stored["logo"], f"use case {use_case}: logo left out of the update was removed: {stored}"
