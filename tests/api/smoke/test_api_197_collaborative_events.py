# tests/api/smoke/test_api_197_collaborative_events.py
#
# Events linked to a collaborative: addEventToCollaborative and
# removeEventFromCollaborative, read back through `collaborative.events`, and the
# publish rule that came with them: any one dataset, use case, published
# publication or published event is enough.
#
# Refused, with the links left as they were: a draft event, an event that does not
# exist, a signed-in user with no role in the collaborative's organization, a caller
# with no account, and any change once the collaborative is published.
# An unpublished event dropping out for readers is test_api_172.
# Setup in tests/api/collaborative_links.py; everything made here is deleted.

import uuid
from contextlib import ExitStack
from functools import partial

import pytest

from tests.api import collaborative_links as links
from tests.api import publications as pub

pytestmark = [pytest.mark.api, pytest.mark.smoke, links.needs_events_api,
              pytest.mark.xdist_group("activity-tracking")]

PAYLOAD = "__typename ... on TypeCollaborative { id } ... on OperationInfo { messages { message } }"
ADD = ("mutation($c: String!, $e: UUID!){ addEventToCollaborative(collaborativeId: $c, eventId: $e)"
       "{ %s } }" % PAYLOAD)
REMOVE = ("mutation($c: String!, $e: UUID!){ removeEventFromCollaborative(collaborativeId: $c, eventId: $e)"
          "{ %s } }" % PAYLOAD)
UNLINK_DATASETS = ("mutation($c: String!){ updateCollaborativeDatasets(collaborativeId: $c, datasetIds: [])"
                   "{ __typename } }")
DRAFT_REFUSED = "Only a published event can be linked."
NOTHING_CONNECTED = "Cannot publish yet: connect at least one dataset, use case, publication or event."


@pytest.fixture(scope="module")
def owner():
    return links.account(links.OWNER)


@pytest.fixture(scope="module")
def outsider(owner):
    return links.outsider(owner)


@pytest.fixture(scope="module")
def published(owner):
    """Two published events of the owner, to link."""
    with ExitStack() as stack:
        yield [stack.enter_context(links.published(owner, "event")) for _ in range(2)]


@pytest.fixture
def collaborative(owner):
    with links.collaborative(owner) as collaborative_id:
        yield collaborative_id


def _linked(owner, collaborative_id):
    return links.ids(links.read(owner, collaborative_id, "events { id }")["events"])


def _messages(body):
    return [e.get("message") for e in body.get("errors") or []]


def test_api_197a_event_is_linked_and_unlinked(owner, published, collaborative):
    first, second = published
    for event in published:
        links.changed(owner, ADD, {"c": collaborative, "e": event})
    linked = _linked(owner, collaborative)
    assert linked == sorted(published), f"collaborative {collaborative} should list events {published}, lists {linked}"

    links.changed(owner, REMOVE, {"c": collaborative, "e": first})
    linked = _linked(owner, collaborative)
    assert linked == [second], f"removing event {first} from collaborative {collaborative} left {linked}, not only {second}"


def test_api_197b_event_unpublished_after_linking_can_still_be_unlinked(owner, collaborative):
    """It no longer shows on the collaborative, but would come back when republished."""
    with links.published(owner, "event") as event:
        links.changed(owner, ADD, {"c": collaborative, "e": event})
        links.set_published(owner, "event", event, publish=False)
        assert _linked(owner, collaborative) == [], f"unpublished event {event} still shows on collaborative {collaborative}"
        links.changed(owner, REMOVE, {"c": collaborative, "e": event})
        links.set_published(owner, "event", event)
        linked = _linked(owner, collaborative)
        assert linked == [], f"event {event} was removed while unpublished, yet collaborative {collaborative} lists {linked}"


@pytest.mark.parametrize("caller", ["owner", "outsider"])
def test_api_197c_draft_event_cannot_be_linked(owner, outsider, caller):
    """The outsider tries the owner's draft on a collaborative of their own."""
    api = owner if caller == "owner" else outsider
    with links.draft(owner, "event") as event, links.draft(api, "collaborative") as mine:
        body = api.gql(ADD, {"c": mine, "e": event})
        assert _messages(body) == [DRAFT_REFUSED] and body.get("data") is None, (
            f"the {caller} linking draft event {event} to collaborative {mine} was not refused: {body}")
        assert _linked(api, mine) == [], f"collaborative {mine} lists events after a refused link"


def test_api_197d_unknown_event_is_refused(owner, collaborative):
    missing = str(uuid.uuid4())
    body = owner.gql(ADD, {"c": collaborative, "e": missing})
    assert _messages(body) == [f"Event {missing} does not exist."] and body.get("data") is None, (
        f"linking an unknown event to collaborative {collaborative} was not refused by name: {body}")


@pytest.fixture(scope="module")
def seeded(owner, published):
    """A collaborative linked to the first event."""
    with links.collaborative(owner) as collaborative_id:
        links.changed(owner, ADD, {"c": collaborative_id, "e": published[0]})
        yield collaborative_id


# Each attempt would visibly change the seeded links if it got through.
ATTEMPTS = {"add": (ADD, 1), "remove": (REMOVE, 0)}


@pytest.mark.parametrize("attempt", list(ATTEMPTS))
@pytest.mark.parametrize("caller", ["outsider", "anonymous"])
def test_api_197e_caller_without_rights_cannot_change_events(
        owner, outsider, anon_graphql_client, published, seeded, caller, attempt):
    send = outsider.gql if caller == "outsider" else partial(pub.gql, anon_graphql_client)
    query, which = ATTEMPTS[attempt]
    body = send(query, {"c": seeded, "e": published[which]})
    links.assert_refused(body, f"{attempt} event on collaborative {seeded} by the {caller}")
    after = _linked(owner, seeded)
    assert after == [published[0]], f"the {caller}'s refused {attempt} left collaborative {seeded} with events {after}"


def test_api_197f_published_collaborative_refuses_event_changes(owner, published):
    collaborative_id = links.ready(owner, "collaborative", links.ORG)
    try:
        links.changed(owner, ADD, {"c": collaborative_id, "e": published[0]})
        links.set_published(owner, "collaborative", collaborative_id)
        for attempt, (query, which) in ATTEMPTS.items():
            body = owner.gql(query, {"c": collaborative_id, "e": published[which]})
            assert any("not in draft status" in m for m in _messages(body)), (
                f"{attempt} event on published collaborative {collaborative_id} was not refused as not a draft: {body}")
            after = _linked(owner, collaborative_id)
            assert after == [published[0]], f"a refused {attempt} left published collaborative {collaborative_id} with {after}"
    finally:
        links.remove(owner, "collaborative", collaborative_id, links.ORG)


@pytest.fixture
def nothing_connected(owner):
    """A collaborative that has everything publishing asks for except a connected item."""
    collaborative_id = links.ready(owner, "collaborative", links.ORG)
    try:
        links.changed(owner, UNLINK_DATASETS, {"c": collaborative_id})
        yield collaborative_id
    finally:
        links.remove(owner, "collaborative", collaborative_id, links.ORG)


@pytest.mark.parametrize("kind", ["dataset", "usecase", "publication", "event"])
def test_api_197g_one_connected_item_is_enough_to_publish(owner, nothing_connected, kind):
    with links.published(owner, kind) as record_id:
        links.connect(owner, nothing_connected, kind, record_id)
        links.set_published(owner, "collaborative", nothing_connected)


@pytest.mark.parametrize("left", ["nothing", "unpublished-event"])
def test_api_197h_nothing_published_connected_refuses_publishing(owner, nothing_connected, left):
    with links.published(owner, "event") as event:
        if left == "unpublished-event":
            links.connect(owner, nothing_connected, "event", event)
            links.set_published(owner, "event", event, publish=False)
        body = links.switch(owner, "collaborative", nothing_connected)
    assert _messages(body) == [NOTHING_CONNECTED], (
        f"publishing collaborative {nothing_connected} with {left} connected was not refused: {body}")
    status = links.read(owner, nothing_connected, "status")["status"]
    assert status == "DRAFT", f"collaborative {nothing_connected} is {status} after a refused publish"
