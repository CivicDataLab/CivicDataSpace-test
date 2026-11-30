# tests/api/smoke/test_api_081_publication_contributors_behavior.py
#
# DataSpaceBackend#333: createPublication/updatePublication's contributorIds
# saves real users as contributors, clears the old authors names on that
# publication, de-duplicates a repeated id, and refuses (nothing saved) when
# an id is not a real user.
#
# UNVERIFIED -- fix applied but not re-executed, no credentials in this
# environment (no TEST_EMAIL_1/TEST_PASSWORD_1). Needs an authenticated run
# (graphql_client_for) to confirm. Collection was checked (4 tests collect
# with no errors); the schema shape this behaviour relies on is proven
# separately in test_api_080_publication_contributor_schema.py.
#
# `other_user_id` was fixed after the first CI run (DataSpaceBackend run
# 46345172683) showed all 4 tests erroring at fixture setup with
# `TypeError: 'NoneType' object is not subscriptable`. The no-args `user`
# assumption this fixture's old docstring flagged as unverified was wrong:
# confirmed live, `{ user { id } }` with no `id`/`username` resolves to
# `null` rather than the caller, so `data["user"]["id"]` raised. The
# self-lookup query is `me`, as already used in
# test_api_072_user_lookup_privacy.py.

import uuid

import pytest

from tests.api import publications as pub
from tests.api.publications import gql

pytestmark = [pytest.mark.api, pytest.mark.smoke]

ZERO = "00000000-0000-0000-0000-000000000000"


@pytest.fixture
def owner(graphql_client_for):
    return graphql_client_for(1)


@pytest.fixture
def other_user_id(graphql_client_for):
    """A real user id, distinct from the owner, to use as a contributor."""
    other = graphql_client_for(2)
    return gql(other, "{ me { id } }")["data"]["me"]["id"]


@pytest.fixture
def drafts(owner):
    made = []

    def make(**fields):
        data = pub.create(owner, **fields)
        made.append(data["id"])
        return data

    yield make
    for publication_id in made:
        pub.delete(owner, publication_id)


def _contributors(owner, publication_id):
    body = gql(
        owner,
        "query($id: UUID!){ getPublication(publicationId:$id){ authors contributors { id fullName } } }",
        {"id": publication_id},
    )
    return body["data"]["getPublication"]


def test_contributor_ids_save_a_user_and_clear_old_author_names(owner, drafts, other_user_id):
    data = drafts(title=pub.unique_title(), authors=["Some Old Name"])
    payload = pub.update(owner, data["id"], contributorIds=[other_user_id])
    assert payload["success"], f"contributorIds was refused: {payload['errors']}"

    saved = _contributors(owner, data["id"])
    assert saved["authors"] == [], f"old author names were not cleared: {saved['authors']}"
    assert [c["id"] for c in saved["contributors"]] == [other_user_id], saved["contributors"]


def test_same_contributor_id_sent_twice_is_saved_once(owner, drafts, other_user_id):
    data = drafts(title=pub.unique_title())
    payload = pub.update(owner, data["id"], contributorIds=[other_user_id, other_user_id])
    assert payload["success"], payload["errors"]

    saved = _contributors(owner, data["id"])
    assert [c["id"] for c in saved["contributors"]] == [other_user_id], (
        f"the same id sent twice was saved more than once: {saved['contributors']}"
    )


def test_unknown_contributor_id_is_refused_and_nothing_saved(owner, drafts, other_user_id):
    data = drafts(title=pub.unique_title())
    # Establish a known-good state first, so we can tell a refusal left it untouched.
    assert pub.update(owner, data["id"], contributorIds=[other_user_id])["success"]

    fake_id = str(uuid.uuid4())
    payload = pub.update(owner, data["id"], contributorIds=[other_user_id, fake_id])
    assert not payload["success"], "an id that is not a real user was accepted as a contributor"
    assert pub.errors_of(payload).get("contributors"), payload["errors"]

    saved = _contributors(owner, data["id"])
    assert [c["id"] for c in saved["contributors"]] == [other_user_id], (
        "a refused contributorIds update changed the saved contributors"
    )


def test_omitting_contributor_ids_keeps_existing_contributors(owner, drafts, other_user_id):
    data = drafts(title=pub.unique_title())
    assert pub.update(owner, data["id"], contributorIds=[other_user_id])["success"]

    # A later update that doesn't mention contributorIds at all must not clear it.
    assert pub.update(owner, data["id"], title="renamed " + pub.unique_title())["success"]

    saved = _contributors(owner, data["id"])
    assert [c["id"] for c in saved["contributors"]] == [other_user_id], (
        "an update that didn't send contributorIds cleared the existing contributors"
    )
