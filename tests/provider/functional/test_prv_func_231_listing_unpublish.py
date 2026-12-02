# tests/provider/functional/test_prv_func_231_listing_unpublish.py
#
# Unpublish from a dashboard listing row, for the kinds that had no test doing it
# (charts 211 and publications 212 do). A published row offers Unpublish and Delete
# but not Edit; Cancel in the confirm dialog keeps it published; Unpublish moves it
# back to a draft, read back through the API. The record is made through the API,
# published only for the length of the test, and deleted at teardown.

import uuid

import pytest

from tests.api import publish_ready as ready
from tests.api.publications import gql

pytestmark = pytest.mark.functional

NOUNS = {"dataset": "dataset", "usecase": "use case", "collaborative": "collaborative", "event": "event", "aimodel": "AI model"}
SECTIONS = {"dataset": "Datasets", "usecase": "Use Cases", "collaborative": "Collaboratives", "event": "Events", "aimodel": "AI Models"}
DRAFT = {"aimodel": "REGISTERED"}
PUBLISHED = {"aimodel": "ACTIVE"}
EVENT = {"location": "Online", "startDate": "2030-01-01", "endDate": "2030-01-02",
         "lumaEmbed": "https://lu.ma/embed/event/evt-apitest/simple"}


def _publish(api, kind, record_id):
    """Fill what publishing needs, then publish; fails if the backend refuses."""
    client = api.client
    api._renew()
    if kind == "dataset":
        ready.make_dataset_publishable(client, record_id, tags=("zz-auto",))
        body = gql(client, "mutation($id: UUID!){ publishDataset(datasetId:$id){ ... on TypeDataset { status } ... on OperationInfo { messages { message } } } }", {"id": record_id})
    elif kind == "usecase":
        ready.make_use_case_publishable(client, record_id)
        body = gql(client, "mutation($id: String!){ publishUseCase(useCaseId:$id){ ... on TypeUseCase { status } ... on OperationInfo { messages { message } } } }", {"id": record_id})
    elif kind == "collaborative":
        ready.make_collaborative_publishable(client, record_id)
        body = gql(client, "mutation($id: String!){ publishCollaborative(collaborativeId:$id){ ... on TypeCollaborative { status } ... on OperationInfo { messages { message } } } }", {"id": record_id})
    elif kind == "event":
        api._mutate("mutation($i: UpdateEventInput!){ updateEvent(input:$i){ success } }", None, {"i": {"id": record_id, **EVENT}})
        body = gql(client, "mutation($id: UUID!){ publishEvent(eventId:$id){ success errors { nonFieldErrors } } }", {"id": record_id})
    else:
        body = gql(client, "mutation($i: UpdateAIModelInput!){ updateAiModel(input:$i){ success errors { nonFieldErrors } } }",
                   {"i": {"id": int(record_id), "isPublic": True, "status": "ACTIVE"}})
    assert not body.get("errors"), f"{kind} {record_id}: publishing failed: {body['errors']}"


def _status(api, kind, record_id):
    rows = api.listing(kind)["data"]
    return next((r["status"] for r in rows if str(r["id"]) == str(record_id)), None)


@pytest.mark.parametrize("kind", list(NOUNS))
def test_prv_func_231_unpublish_from_the_listing(kind, open_listing, provider_api, cleanup):
    name = f"zz-auto-up-{uuid.uuid4().hex[:8]}"
    record_id = provider_api.create_draft(kind, name)
    cleanup.track(kind, record_id)
    _publish(provider_api, kind, record_id)
    published, draft = PUBLISHED.get(kind, "PUBLISHED"), DRAFT.get(kind, "DRAFT")
    assert _status(provider_api, kind, record_id) == published, f"{kind} {record_id} is not {published} before the UI step"

    table = open_listing("individual", SECTIONS[kind])
    table.search(name)
    rows = table.wait_for_rows(lambda r: [x["title"] for x in r] == [name], f"{name!r} is not listed")
    assert rows[0]["status"] == "Published", f"{kind} {record_id} lists as {rows[0]['status']!r}, not Published"
    buttons = " | ".join(table.row_buttons(name))
    assert "Unpublish" in buttons and "Delete" in buttons and "Edit" not in buttons, f"A published {kind} row offers {buttons!r}"

    table.row_action(name, "Unpublish")
    dialog = table.dialog_text()
    assert f"Unpublish {NOUNS[kind]}?" in dialog and name in dialog, f"The dialog says {dialog!r}"
    table.answer_dialog("Cancel")
    assert _status(provider_api, kind, record_id) == published, f"Cancel unpublished {kind} {record_id}"
    assert table.rows()[0]["status"] == "Published", "The row stopped reading Published after Cancel"

    table.row_action(name, "Unpublish").answer_dialog("Unpublish")
    assert table.toast_shown(f"Unpublished {NOUNS[kind]} successfully"), f"No success toast after unpublishing {kind} {record_id}"
    table.wait_for_rows(lambda r: [(x["title"], x["status"]) for x in r] == [(name, "Draft")], f"{name!r} did not return to Draft")
    assert _status(provider_api, kind, record_id) == draft, f"{kind} {record_id} is {_status(provider_api, kind, record_id)} after Unpublish, expected {draft}"
