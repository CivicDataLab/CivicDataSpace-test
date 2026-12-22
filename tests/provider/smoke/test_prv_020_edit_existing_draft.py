# tests/provider/smoke/test_prv_020_edit_existing_draft.py
#
# Resuming an existing draft: open it in its editor, change fields (the editor
# autosaves), reload from the backend and find them saved. The create tests only
# read back what they typed in the same session, which a form that never reached
# the backend would also pass.
#
# The editor is opened by URL. That the listing shows the draft and that its Edit
# action opens the editor is prv_018's job (every kind, both scopes).
#
# The draft comes from the API under a 'zz-auto-' name and is deleted by the
# `cleanup` fixture. Run the individual and the org cases with the account that
# owns them (TEST_USER_INDEX), e.g. `-k individual` / `-k org`.

import re
import uuid

import pytest

from pages.provider.create_ai_model_page import CreateAiModelPage
from pages.provider.create_collaborative_page import CreateCollaborativePage
from pages.provider.create_dataset_page import CreateDatasetPage
from pages.provider.create_usecase_page import CreateUsecasePage
from pages.provider.editor_wizard_page import EditorWizardPage

pytestmark = pytest.mark.spread  # independent tests: may run on any worker

# kind -> the editor step under test, below the owner's dashboard URL.
EDIT_PATHS = {
    "dataset": "dataset/{id}/edit/metadata",
    "usecase": "usecases/edit/{id}/builder",
    "collaborative": "collaboratives/edit/{id}/about",
    "aimodel": "aimodels/edit/{id}/details",
}
DASHBOARD = re.compile(r"^https?://[^/]+(?:/[a-z]{2})?/dashboard")
SELF_DASHBOARD = re.compile(DASHBOARD.pattern + r"/self/[^/]+")


def _dashboard_url(home, provider_api, org):
    """The owner's dashboard URL: the org's from its slug, the individual's from My Dashboard."""
    if org:
        return f"{DASHBOARD.search(home.driver.current_url).group(0)}/organization/{provider_api.org_slug(org)}"
    home.goto_my_dashboard().wait_with_timeout(30).until(
        lambda d: SELF_DASHBOARD.search(d.current_url), message="My Dashboard never opened")
    return SELF_DASHBOARD.search(home.driver.current_url).group(0)


def _edit_dataset(driver, sector, stem):
    """Metadata step: title, description, sector, source website."""
    page = CreateDatasetPage(driver).wait_until_synced()  # opened on this step
    page.enter_title(f"{stem} renamed").wait_until_synced()
    page.enter_description(f"Edited description {stem}").wait_until_synced()
    page.select_sectors([sector]).wait_until_synced()
    page.enter_source_website("https://example.com/edited").wait_until_synced()

    def check():
        reloaded = page.reload()
        assert reloaded.get_title_value() == f"{stem} renamed"
        assert f"Edited description {stem}" in reloaded.get_description_value()
        assert sector in reloaded.get_selected_sectors()
        assert reloaded.get_source_website_value() == "https://example.com/edited"

    return check


def _edit_usecase(driver, sector, stem):
    """Builder: title, subtitle, a text block. Connect: sector."""
    page = CreateUsecasePage(driver).wait_until_synced()  # opened on this step
    page.enter_title(f"{stem} renamed").wait_until_synced()
    page.enter_subtitle(f"Edited subtitle {stem}").wait_until_synced()
    page.add_text_block(f"Edited block {stem}").done_editing().wait_until_synced()
    page.open_step("connect")  # Continue is blocked until a thumbnail is uploaded
    page.select_sectors([sector]).wait_until_synced()

    def check():
        assert sector in page.reload().get_selected_sectors()
        builder = page.open_step("builder")
        assert builder.get_title_value() == f"{stem} renamed"
        assert builder.get_subtitle_value() == f"Edited subtitle {stem}"
        assert builder.has_saved_text_block(f"Edited block {stem}"), "The text block was not saved"

    return check


def _edit_collaborative(driver, sector, stem):
    """About: name, description, platform link, sector."""
    page = CreateCollaborativePage(driver).wait_until_synced()  # opened on this step
    page.edit_collaborative_name(f"{stem} renamed").wait_until_synced()
    page.enter_description(f"Edited description {stem}").wait_until_synced()
    page.enter_platform_url("https://example.com/edited").wait_until_synced()
    page.select_sectors([sector]).wait_until_synced()

    def check():
        reloaded = page.reload()
        reloaded.wait_with_timeout(20).until(  # the form fills in after the page loads
            lambda d: reloaded.get_collaborative_name_value() == f"{stem} renamed",
            message=f"The name field read {reloaded.get_collaborative_name_value()!r} after the reload, not the saved name")
        assert f"Edited description {stem}" in reloaded.get_description_value()
        assert sector in reloaded.get_selected_sectors()
        assert reloaded.get_platform_url_value() == "https://example.com/edited"

    return check


def _edit_aimodel(driver, sector, stem):
    """Model Information: name, description, intended use, sector."""
    page = CreateAiModelPage(driver).wait_until_synced()  # opened on this step
    page.enter_model_name(f"{stem} renamed").wait_until_synced()
    page.enter_description(f"Edited description {stem}").wait_until_synced()
    page.enter_intended_use(f"Edited intended use {stem}").wait_until_synced()
    page.select_sectors([sector]).wait_until_synced()

    def check():
        reloaded = page.reload()
        reloaded.wait_with_timeout(20).until(  # the form fills in after the page loads
            lambda d: reloaded.get_model_name_value() == f"{stem} renamed",
            message=f"The name field read {reloaded.get_model_name_value()!r} after the reload, not the saved name")
        assert f"Edited description {stem}" in reloaded.get_description_text()
        assert sector in reloaded.get_selected_sectors()
        assert reloaded.get_intended_use_value() == f"Edited intended use {stem}"

    return check


EDITORS = {
    "dataset": _edit_dataset,
    "usecase": _edit_usecase,
    "collaborative": _edit_collaborative,
    "aimodel": _edit_aimodel,
}

scopes = pytest.mark.parametrize(
    "scope",
    [pytest.param("individual", marks=pytest.mark.smoke), "org"],
)


@pytest.mark.functional
@scopes
@pytest.mark.parametrize("kind", list(EDITORS))
def test_prv_020_edit_existing_draft_persists(
    scope, kind, driver, logged_in_provider, provider_api, cleanup, sector_name, request
):
    """
    Test Case ID: test_prv_020_edit_existing_draft_persists
    Edits made to an existing draft in its editor are still there after a reload.
    Steps:
      1. Create a draft through the API
      2. Open it in its editor by URL
      3. Change its fields in the editor and wait for the autosave
      4. Reload from the backend and read every field back
    """
    org = request.getfixturevalue("writable_org") if scope == "org" else None
    stem = f"zz-auto-ed-{uuid.uuid4().hex[:8]}"
    draft_id = provider_api.create_draft(kind, stem, org)
    cleanup.track(kind, draft_id, org)

    base = _dashboard_url(logged_in_provider, provider_api, org)
    driver.get(f"{base}/{EDIT_PATHS[kind].format(id=draft_id)}")
    EditorWizardPage(driver).wait_for_editor()

    EDITORS[kind](driver, sector_name, stem)()
