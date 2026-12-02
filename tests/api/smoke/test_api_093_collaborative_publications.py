# tests/api/smoke/test_api_093_collaborative_publications.py
#
# Publications linked to a collaborative: addPublicationToCollaborative,
# removePublicationFromCollaborative and updateCollaborativePublications, read
# back through `collaborative`. Only a published publication may be linked
# (api/services/publication_linking.py), so this module creates and publishes
# its own, the way test_api_022 does for use cases, and deletes them afterwards.
#
# A draft publication is refused by name. A signed-in user with no role in the
# collaborative's organization, or a caller with no account, is refused and the
# links stay as they were. Setup in tests/api/collaborative_links.py.

from contextlib import ExitStack, contextmanager
from functools import partial

import pytest

from tests.api import collaborative_links as links
from tests.api import publications as pub

pytestmark = [pytest.mark.api, pytest.mark.smoke]

PAYLOAD = "__typename ... on TypeCollaborative { id } ... on OperationInfo { messages { message } }"
ADD = ("mutation($c: String!, $p: UUID!){ addPublicationToCollaborative(collaborativeId: $c, publicationId: $p)"
       "{ %s } }" % PAYLOAD)
REMOVE = ("mutation($c: String!, $p: UUID!){ removePublicationFromCollaborative(collaborativeId: $c, "
          "publicationId: $p){ %s } }" % PAYLOAD)
UPDATE = ("mutation($c: String!, $p: [UUID!]!){ updateCollaborativePublications(collaborativeId: $c, "
          "publicationIds: $p){ %s } }" % PAYLOAD)
DRAFT_REFUSED = "Only a published resource can be linked."


@pytest.fixture(scope="module")
def owner():
    return links.account(links.OWNER)


@pytest.fixture(scope="module")
def outsider(owner):
    return links.outsider(owner)


@contextmanager
def _published(owner):
    fields = {**pub.complete_fields(owner.client), "title": links.title("publication")}
    publication_id = pub.create(owner.client, **fields)["id"]
    try:
        result = pub.publish(owner.client, publication_id)
        assert result["success"], f"publishing publication {publication_id} failed: {result['errors']}"
        yield publication_id
    finally:
        error = owner.delete("publication", publication_id)
        assert error is None, f"could not delete publication {publication_id} from dev: {error}"


@pytest.fixture(scope="module")
def published(owner):
    """Two published publications of the owner, to link."""
    with ExitStack() as stack:
        yield [stack.enter_context(_published(owner)) for _ in range(2)]


@pytest.fixture
def collaborative(owner):
    with links.collaborative(owner) as collaborative_id:
        yield collaborative_id


def _linked(owner, collaborative_id):
    return links.ids(links.read(owner, collaborative_id, "publications { id }")["publications"])


def test_api_093_publication_is_linked_and_unlinked(owner, published, collaborative):
    publication = published[0]
    links.changed(owner, ADD, {"c": collaborative, "p": publication})
    linked = _linked(owner, collaborative)
    assert linked == [publication], (
        f"publication {publication} added to collaborative {collaborative} does not read back: {linked}")

    links.changed(owner, REMOVE, {"c": collaborative, "p": publication})
    linked = _linked(owner, collaborative)
    assert linked == [], f"publication {publication} removed from collaborative {collaborative} is still linked: {linked}"


def test_api_093_update_publications_replaces_the_list(owner, published, collaborative):
    first, second = published
    links.changed(owner, UPDATE, {"c": collaborative, "p": [first, second]})
    linked = _linked(owner, collaborative)
    assert linked == sorted([first, second]), (
        f"collaborative {collaborative} should list publications {first} and {second}, lists {linked}")

    links.changed(owner, UPDATE, {"c": collaborative, "p": [second]})
    linked = _linked(owner, collaborative)
    assert linked == [second], (
        f"updating collaborative {collaborative} to publication {second} alone left {linked}: {first} was not dropped")


def test_api_093_draft_publication_cannot_be_linked(owner, collaborative):
    with links.draft(owner, "publication") as draft:
        body = owner.gql(ADD, {"c": collaborative, "p": draft})
        messages = [e.get("message") for e in body.get("errors") or []]
        assert messages == [DRAFT_REFUSED] and body.get("data") is None, (
            f"linking draft publication {draft} to collaborative {collaborative} was not refused: {body}")
    linked = _linked(owner, collaborative)
    assert linked == [], f"collaborative {collaborative} lists publications after a refused link: {linked}"


@pytest.fixture(scope="module")
def seeded(owner, published):
    """A collaborative linked to the first publication."""
    with links.collaborative(owner) as collaborative_id:
        links.changed(owner, ADD, {"c": collaborative_id, "p": published[0]})
        yield collaborative_id, _linked(owner, collaborative_id)


# Each attempt would visibly change the seeded links if it got through.
ATTEMPTS = {
    "add": (ADD, lambda p: {"p": p[1]}),
    "remove": (REMOVE, lambda p: {"p": p[0]}),
    "update": (UPDATE, lambda p: {"p": []}),
}


@pytest.mark.parametrize("caller,attempt", [("outsider", a) for a in ATTEMPTS] + [("anonymous", "add")])
def test_api_093_caller_without_rights_cannot_change_publications(
        owner, outsider, anon_graphql_client, published, seeded, caller, attempt):
    collaborative_id, before = seeded
    assert before == [published[0]], f"seeded collaborative {collaborative_id} does not list {published[0]}: {before}"
    send = outsider.gql if caller == "outsider" else partial(pub.gql, anon_graphql_client)
    query, variables = ATTEMPTS[attempt]
    body = send(query, {"c": collaborative_id, **variables(published)})
    links.assert_refused(body, f"{attempt} publication on collaborative {collaborative_id} by the {caller}")
    after = _linked(owner, collaborative_id)
    assert after == before, f"the {caller}'s refused {attempt} changed collaborative {collaborative_id}: {before} -> {after}"
