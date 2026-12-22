# tests/provider/smoke/test_prv_021_wizard_validation.py
#
# What each editor wizard step does when Continue is pressed with required
# fields missing: it must stay on the step, say what is missing, show that
# message where the user can see it, and tie each field error to its control.
#
# The messages are the product's own wording. Where the provider exploration
# found the behaviour wrong, the test states the CORRECT behaviour, so it fails
# until the product is fixed.
# The draft comes from the API ('zz-auto-' name) and the `cleanup` fixture
# deletes it. The browser opens the step by URL; earlier steps not under test
# are filled through the API.

import uuid

import pytest

from pages.provider.route_i_page import RouteIPage
from pages.provider.wizard_validation_page import WizardValidationPage
from tests.api.publish_ready import connect_dataset

pytestmark = pytest.mark.spread  # independent tests: may run on any worker

EDIT_PATH = {"dataset": "dataset/{id}/edit/{step}", "usecase": "usecases/edit/{id}/{step}",
             "collaborative": "collaboratives/edit/{id}/{step}", "aimodel": "aimodels/edit/{id}/{step}"}
USECASE_SECTOR = """mutation($i: UpdateUseCaseMetadataInput!){ addUpdateUsecaseMetadata(updateMetadataInput:$i){
  ... on TypeUseCase { id } } }"""

# (kind, step) -> the messages the step shows when it is empty
MESSAGES = {
    ("dataset", "resources"): ["Add at least one dataset file to continue."],
    ("dataset", "metadata"): ["Description is required", "Sector is required", "Tags are required"],
    ("usecase", "builder"): ["Upload a thumbnail image"],
    ("usecase", "connect"): ["Select at least one SDG goal", "Select at least one sector", "Connect at least one dataset"],
    ("collaborative", "about"): ["Add a description to continue", "Select at least one sector", "Select at least one SDG goal"],
    ("aimodel", "versions"): ["Add a version to continue."],
    ("aimodel", "details"): ["Add a description of the model.", "Select at least one sector."],
}

def _new_draft(kind, provider_api, cleanup):
    record_id = provider_api.create_draft(kind, f"zz-auto-vd-{uuid.uuid4().hex[:8]}")
    cleanup.track(kind, record_id, None)
    return record_id


def _open_step(kind, step, record_id, driver, base_url, provider_dashboard):
    """Open draft `record_id` of the signed-in user at `step` by URL."""
    base = RouteIPage(driver).dashboard_base(base_url, "individual", None)
    driver.get(f"{base}/{EDIT_PATH[kind].format(id=record_id, step=step)}")
    page = WizardValidationPage(driver)
    page.wait_for_editor().wait_until_synced()
    assert driver.current_url.split("?")[0].endswith(f"/{step}"), f"{kind} draft did not open on {step}: {driver.current_url}"
    return page


@pytest.mark.functional
@pytest.mark.parametrize("kind,step", list(MESSAGES), ids=lambda v: v)
def test_prv_021_failed_continue_says_what_is_missing(kind, step, driver, base_url, provider_dashboard, provider_api, cleanup):
    """
    Test Case ID: test_prv_021_failed_continue_says_what_is_missing
    Continue on an empty step stays put and lists every missing required field.
    Steps:
      1. Create a draft through the API, open it and go to the step
      2. Press Continue with nothing filled in
      3. The editor stays on the step and shows each required-field message
    """
    page = _open_step(kind, step, _new_draft(kind, provider_api, cleanup), driver, base_url, provider_dashboard)
    messages = MESSAGES[(kind, step)]
    page.press_continue(messages[0])
    missing = page.missing_messages(messages)
    assert not missing, f"{kind}/{step}: no message for {missing}"


IN_VIEW_CASES = [
    pytest.param("dataset", "resources", id="dataset-resources"),
    pytest.param("dataset", "metadata", id="dataset-metadata"),
    pytest.param("usecase", "builder", id="usecase-builder"),
    pytest.param("usecase", "connect-sdg", id="usecase-connect-sdg-only"),
    pytest.param("aimodel", "details", id="aimodel-details"),
]


@pytest.mark.functional
@pytest.mark.parametrize("kind,step", IN_VIEW_CASES)
def test_prv_021_failed_continue_shows_an_error_in_view(kind, step, driver, base_url, provider_dashboard, provider_api, cleanup):
    """
    Test Case ID: test_prv_021_failed_continue_shows_an_error_in_view
    After a failed Continue at least one error is visible without scrolling.
    The 'connect-sdg' case has everything but the SDG goal filled in, so SDG is
    the only message there is.
    Steps:
      1. Create a draft, open it and go to the step (for connect-sdg, give it
         a sector and a dataset through the API first)
      2. Press Continue
      3. One of the messages sits inside the visible part of the window
    """
    record_id = _new_draft(kind, provider_api, cleanup)
    if step == "connect-sdg":
        sector = provider_api.gql("{ sectors { id } }")["data"]["sectors"][0]["id"]
        body = provider_api.gql(USECASE_SECTOR, {"i": {"id": record_id, "metadata": [], "tags": None,
                                                    "sectors": [sector], "sdgs": [], "geographies": []}})
        assert not body.get("errors"), f"giving use case {record_id} a sector failed: {body['errors']}"
        connect_dataset(provider_api.client, "UseCase", record_id)
        page = _open_step(kind, "connect", record_id, driver, base_url, provider_dashboard)
        messages = ["Select at least one SDG goal"]
    else:
        page = _open_step(kind, step, _new_draft(kind, provider_api, cleanup), driver, base_url, provider_dashboard)
        messages = MESSAGES[(kind, step)]
    page.press_continue(messages[0])
    assert page.any_in_view(messages), (
        f"{kind}/{step}: none of {messages} is inside the visible window after Continue; "
        f"boxes {[page.message_box(m) for m in messages]}"
    )


ASSOCIATION_CASES = [
    pytest.param(kind, step, id=f"{kind}-{step}")
    for kind, step in [("dataset", "metadata"), ("usecase", "connect"), ("collaborative", "about"), ("aimodel", "details")]
]


@pytest.mark.functional
@pytest.mark.parametrize("kind,step", ASSOCIATION_CASES)
def test_prv_021_field_errors_are_linked_to_their_controls(kind, step, driver, base_url, provider_dashboard, provider_api, cleanup):
    """
    Test Case ID: test_prv_021_field_errors_are_linked_to_their_controls
    Each field error belongs to a control marked aria-invalid whose
    aria-describedby names the error, so assistive technology can announce it.
    Steps:
      1. Create a draft, open it and go to the step
      2. Press Continue with nothing filled in
      3. No visible field error is left without a control pointing at it
    """
    page = _open_step(kind, step, _new_draft(kind, provider_api, cleanup), driver, base_url, provider_dashboard)
    page.press_continue(MESSAGES[(kind, step)][0])
    orphans = page.unassociated_errors()
    assert not orphans, f"{kind}/{step}: errors with no aria-invalid control pointing at them: {orphans}"
