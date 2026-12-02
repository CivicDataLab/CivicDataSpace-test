# tests/api/smoke/test_api_111_publication_contributors.py
#
# Publication contributors are linked users (contributorIds), not name strings
# (DataSpaceBackend#334, fixed in #333). Writes to dev only: drafts are deleted in teardown.

import pytest

from tests.api import publications as pub

pytestmark = [pytest.mark.api, pytest.mark.smoke]

READ = "query($id: UUID!){ getPublication(publicationId:$id){ authors contributors { id username } } }"


@pytest.fixture
def owner(graphql_client_for):
    return graphql_client_for(1)


@pytest.fixture
def draft(owner):
    data = pub.create(owner, title=pub.unique_title(), authors=["Old Name"])
    yield data["id"]
    pub.delete(owner, data["id"])


def _me(owner):
    return pub.gql(owner, "{ me { id } }")["data"]["me"]["id"]


def _saved(owner, pid):
    body = pub.gql(owner, READ, {"id": pid})
    assert "errors" not in body, "contributors is not in the schema: " + str(body["errors"])
    return body["data"]["getPublication"]


def test_contributor_ids_are_saved_as_users_once_and_clear_author_names(owner, draft):
    me = _me(owner)
    assert pub.update(owner, draft, contributorIds=[me, me])["success"]
    saved = _saved(owner, draft)
    assert [c["id"] for c in saved["contributors"]] == [me], "same id twice, or not linked as a user"
    assert saved["authors"] == [], "author names survived contributorIds"


def test_omitting_contributor_ids_keeps_them_and_empty_list_clears(owner, draft):
    me = _me(owner)
    pub.update(owner, draft, contributorIds=[me])
    assert pub.update(owner, draft, description="x")["success"]
    assert len(_saved(owner, draft)["contributors"]) == 1, "an update without contributorIds dropped them"
    pub.update(owner, draft, contributorIds=[])
    assert _saved(owner, draft)["contributors"] == []


def test_unknown_contributor_id_is_refused_and_saves_nothing(owner, draft):
    payload = pub.update(owner, draft, contributorIds=["999999999"], description="should not save")
    assert not payload["success"], "a user id that does not exist was accepted"
    assert "contributors" in pub.errors_of(payload), payload["errors"]
    assert _saved(owner, draft)["contributors"] == []
