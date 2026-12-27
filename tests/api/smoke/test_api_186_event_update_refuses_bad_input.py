# tests/api/smoke/test_api_186_event_update_refuses_bad_input.py
#
# The event editor refuses a bad Luma embed and an end date before the start (prv_func_204),
# but that is the browser. updateEvent must refuse the same input itself and keep what was
# saved, so a direct API call cannot store a non-Luma iframe or an impossible date range.
# Account 4's own draft, filled with valid values first, deleted at teardown.

import uuid

import pytest

from tests.api.smoke.test_api_056_org_role_matrix import accounts  # noqa: F401 (fixture)
from tests.provider.functional.test_prv_func_204_event_wizard_validation import BAD_EMBEDS

pytestmark = [pytest.mark.api, pytest.mark.smoke]

ACCOUNT = 4
GOOD = {"location": "Online", "startDate": "2030-01-10", "endDate": "2030-01-11",
        "lumaEmbed": "https://lu.ma/embed/event/evt-zzauto/simple"}
UPDATE = ("mutation($i: UpdateEventInput!){ updateEvent(input:$i){ success "
          "errors { fieldErrors { field messages } nonFieldErrors } } }")
READ = "query($id: UUID!){ event(eventId:$id){ startDate endDate lumaEmbed { src } } }"
CASES = {**{f"embed: {k}": {"lumaEmbed": v} for k, v in BAD_EMBEDS.items()},
         "end before start": {"startDate": "2030-01-10", "endDate": "2030-01-09"}}


@pytest.mark.parametrize("change", CASES.values(), ids=CASES.keys())
def test_api_186_update_refuses_and_keeps_the_saved_event(accounts, change):
    api = accounts[ACCOUNT]
    eid = api.create_draft("event", f"zz-auto-evt-{uuid.uuid4().hex[:8]}")
    try:
        assert api.gql(UPDATE, {"i": {"id": eid, **GOOD}})["data"]["updateEvent"]["success"], f"valid values refused on event {eid}"
        before = api.gql(READ, {"id": eid})["data"]["event"]
        body = api.gql(UPDATE, {"i": {"id": eid, **change}})
        after = api.gql(READ, {"id": eid})["data"]["event"]
        assert after == before, f"updateEvent {change} changed event {eid}: {before} -> {after}; response {body}"
        result = (body.get("data") or {}).get("updateEvent") or {}
        assert result.get("success") is False, f"updateEvent {change} on event {eid} was not refused: {body}"
    finally:
        api.delete("event", eid)
