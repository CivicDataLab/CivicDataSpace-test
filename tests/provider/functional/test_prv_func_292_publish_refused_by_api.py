# tests/provider/functional/test_prv_func_292_publish_refused_by_api.py
#
# Review & Publish when the API refuses: the page loaded with everything ready, then
# the record's datasets were removed (another tab, another editor). Publish must say
# why in a readable toast, stay on the step, and leave the record a draft. Both
# kinds; the record is made publish-ready through the API in the account's own org
# and deleted at teardown.
# Known failure: both pages toast the raw GraphQL client error (the reason followed
# by ': {"response": ..., "request": ...}') instead of the reason alone.

import json

import pytest

from pages.provider.create_collaborative_page import CreateCollaborativePage
from pages.provider.create_usecase_page import CreateUsecasePage
from tests.api.smoke.test_api_170_publish_rights_by_role import KINDS, ready_draft

pytestmark = pytest.mark.functional

# The editor counts only content blocks with an id (publish_ready's summary has none).
CONTENT = json.dumps({"version": 1, "blocks": [{"id": "b1", "type": "text", "html": "<p>zz-auto refused publish</p>"}]})

# kind -> (page, dashboard path, dataset list mutation, what the API may say is missing)
CASES = {
    "usecase": (CreateUsecasePage, "usecases", "updateUsecaseDatasets(useCaseId: $i, datasetIds: [])",
                ["Cannot publish yet: connect at least one dataset."]),
    "collaborative": (CreateCollaborativePage, "collaboratives",
                      "updateCollaborativeDatasets(collaborativeId: $i, datasetIds: [])",
                      # The second wording comes with events on a collaborative (DataSpaceFrontend#604).
                      ["Cannot publish yet: connect at least one dataset or use case.",
                       "Cannot publish yet: connect at least one dataset, use case, publication or event."]),
}


@pytest.mark.parametrize("kind", list(CASES))
def test_prv_func_292_refused_publish_says_why_and_stays_a_draft(kind, driver, base_url, logged_in_provider,
                                                                 provider_api, cleanup, writable_org):
    page_class, path, unlink, reasons = CASES[kind]
    record_id = ready_draft(provider_api, kind, writable_org)
    cleanup.track(kind, record_id, writable_org)
    if kind == "usecase":
        body = provider_api.gql("mutation($d: UseCaseInputPartial!){ updateUseCase(data: $d){ id } }",
                                {"d": {"id": record_id, "summary": CONTENT}})
        assert not body.get("errors"), f"setting the content of use case {record_id} failed: {body['errors']}"
    driver.get(f"{base_url}/dashboard/organization/{provider_api.org_slug(writable_org)}/{path}/edit/{record_id}/publish")
    page = page_class(driver)
    page.wait_for_editor()
    page.wait_with_timeout(30).until(lambda d: page.is_publish_enabled(), message=f"{kind} {record_id}: Publish never enabled")

    body = provider_api.gql("mutation($i: String!){ %s { __typename } }" % unlink, {"i": record_id})
    assert not body.get("errors"), f"removing the datasets of {kind} {record_id} failed: {body['errors']}"
    page.press_publish()
    toast = page.toast_text("Cannot publish yet")  # read now: the toast fades

    assert driver.current_url.endswith("/publish"), f"{kind} {record_id}: a refused Publish left the step for {driver.current_url}"
    field = KINDS[kind][1]
    status = provider_api.gql("query($i: ID!){ %s(pk: $i){ status } }" % field, {"i": record_id})["data"][field]["status"]
    assert status == "DRAFT", f"{kind} {record_id} is {status} after a refused Publish"
    assert toast.strip() in reasons, f"{kind} {record_id}: refused Publish showed {toast[:300]!r}, expected {reasons}"
