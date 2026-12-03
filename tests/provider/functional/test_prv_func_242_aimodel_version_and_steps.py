# tests/provider/functional/test_prv_func_242_aimodel_version_and_steps.py
#
# AI model wizard: editing an existing version (name, lifecycle stage, Primary),
# the Primary badges, the Review & Publish blockers and their Fix and Edit
# actions, Previous, and the Model Website check on Model Information. Arranged
# through the API on a draft the test creates, done in the UI, read back through
# getAiModel. Nothing is published and no access method is called.

import re

import pytest

from pages.provider.route_q_aimodel_page import RouteQAiModelPage
from tests.provider.functional.test_prv_func_202_aimodel_wizard_validation import new_draft

pytestmark = pytest.mark.functional

READ = ("query($m: Int!){ getAiModel(modelId:$m){ metadata versions { id version isLatest lifecycleStage providers { id isPrimary "
        "provider providerModelId apiEndpointUrl config } } } }")
NEW_VERSION = "mutation($i: CreateAIModelVersionInput!){ createAiModelVersion(input:$i){ success data { id } } }"
NEW_PROVIDER = "mutation($i: CreateVersionProviderInput!){ createVersionProvider(input:$i){ success errors { nonFieldErrors } data { id } } }"
URL = "https://example.org/zz-auto/alpha"


def _read(api, model):
    body = api.gql(READ, {"m": model})
    assert not body.get("errors"), body["errors"]
    return body["data"]["getAiModel"]


def _versions(api, model):
    return {v["version"]: v for v in _read(api, model)["versions"]}


def _version(api, model_id, name, **extra):
    body = api.gql(NEW_VERSION, {"i": {"modelId": model_id, "version": name, **extra}})
    assert body["data"]["createAiModelVersion"]["success"], body
    return int(body["data"]["createAiModelVersion"]["data"]["id"])


def _provider(api, version_id, **fields):
    body = api.gql(NEW_PROVIDER, {"i": {"versionId": version_id, "isPrimary": True, **fields}})
    assert body["data"]["createVersionProvider"]["success"], body
    return body


@pytest.fixture
def draft(driver, base_url, test_credentials, delete_draft_after):
    new_draft(driver, base_url, test_credentials, delete_draft_after)
    return int(re.search(r"/aimodels/edit/(\d+)", driver.current_url).group(1))


@pytest.fixture
def two_versions(driver, draft, provider_api):
    """Version 1.0 with one access method, and an empty version 2.0, which a new version makes the Primary one."""
    v1 = _version(provider_api, draft, "1.0")
    _provider(provider_api, v1, provider="CUSTOM", providerModelId="zz-auto-alpha", apiEndpointUrl=URL, apiAuthType="NONE",
              config={"name": "Alpha"})
    _version(provider_api, draft, "2.0")
    page = RouteQAiModelPage(driver, timeout=30).reload_versions()
    return page, draft


@pytest.mark.timeout(600)
def test_prv_func_242a_edit_version_name_and_lifecycle(two_versions, provider_api):
    page, model_id = two_versions
    assert _versions(provider_api, model_id)["2.0"]["lifecycleStage"] == "DEVELOPMENT", "A new version does not start in Development"
    page.open_version_sheet_of("2.0").set_version(name="2.1", lifecycle="Production")
    page.press_save_version()

    assert page.shows_message("Version updated successfully!"), f"No success message after saving the edit of version 2.0 on model {model_id}"
    versions = _versions(provider_api, model_id)
    assert set(versions) == {"1.0", "2.1"}, f"Model {model_id} has versions {sorted(versions)}, expected 1.0 and 2.1"
    assert versions["2.1"]["lifecycleStage"] == "PRODUCTION", f"Version 2.1 is {versions['2.1']['lifecycleStage']}, expected PRODUCTION"
    assert versions["1.0"]["lifecycleStage"] == "DEVELOPMENT", "Editing 2.0 changed the stage of 1.0"
    assert "Production" in page.reload_versions().version_row_text("2.1"), "The version list does not show the new stage"


@pytest.mark.timeout(600)
def test_prv_func_242b_edit_version_without_name_is_refused(two_versions, provider_api):
    page, model_id = two_versions
    page.open_version_sheet_of("2.0").clear_version_name().set_version(lifecycle="Testing")
    page.press_save_version()

    assert page.shows_message("Please enter a version number"), "An empty version name was not refused"
    versions = _versions(provider_api, model_id)
    assert set(versions) == {"1.0", "2.0"}, f"Model {model_id} has versions {sorted(versions)} after a refused edit"
    assert versions["2.0"]["lifecycleStage"] == "DEVELOPMENT", "A refused edit still changed the stage"


@pytest.mark.timeout(600)
def test_prv_func_242c_make_another_version_primary(two_versions, provider_api):
    page, model_id = two_versions
    assert page.version_row_has_primary("2.0") and not page.version_row_has_primary("1.0", timeout=2), \
        "Before the change the Primary badge is not on 2.0 alone"

    page.open_version_sheet_of("1.0")
    assert page.sheet_primary_state() == (False, True), f"Set as Primary Version on 1.0 is {page.sheet_primary_state()}, expected unchecked and enabled"
    page.toggle_sheet_primary().press_save_version()

    assert page.shows_message("Version updated successfully!"), f"No success message after making 1.0 primary on model {model_id}"
    latest = {n: v["isLatest"] for n, v in _versions(provider_api, model_id).items()}
    assert latest == {"1.0": True, "2.0": False}, f"Primary flags of model {model_id} are {latest}, expected only 1.0"
    page.reload_versions()
    assert page.version_row_has_primary("1.0") and not page.version_row_has_primary("2.0", timeout=2), "The Primary badge did not move to 1.0"


@pytest.mark.timeout(600)
def test_prv_func_242d_single_version_and_method_show_primary(driver, draft, provider_api):
    v1 = _version(provider_api, draft, "1.0")
    _provider(provider_api, v1, provider="CUSTOM", providerModelId="zz-auto-alpha", apiEndpointUrl=URL, apiAuthType="NONE", config={"name": "Alpha"})
    page = RouteQAiModelPage(driver, timeout=30).reload_versions()

    assert page.version_row_has_primary("1.0"), "The only version has no Primary badge"
    page.open_version("1.0")
    assert page.sheet_primary_state() == (True, False), f"Set as Primary Version on the only version is {page.sheet_primary_state()}, expected checked and disabled"
    assert page.access_method_has_primary("Alpha"), "The only access method has no Primary tag"


UPDATE_PROVIDER = "mutation($i: UpdateVersionProviderInput!){ updateVersionProvider(input:$i){ success } }"
NO_VERSION = "Add a version."
NO_METHOD = "Add at least one access method to the Primary version."
INCOMPLETE = "Complete the primary access method before publishing."


def _review(page):
    page.open_step("publish")
    return page.page_text()


@pytest.mark.timeout(900)
def test_prv_func_242e_review_blockers_follow_the_access_method(driver, draft, provider_api):
    """Each state of the Primary version's access method shows its own Review item, and Publish stays off while any item is left."""
    page = RouteQAiModelPage(driver, timeout=30)

    text = _review(page)
    assert "Needs attention" in text and NO_VERSION in text, f"Model {draft} has no version but Review does not say so:\n{text}"
    assert NO_METHOD not in text and INCOMPLETE not in text, f"Review lists access method items for a model with no version:\n{text}"
    assert not page.publish_enabled(), "Publish AI Model is enabled for a model with no version"
    page.press_fix(-1)
    page.wait_with_timeout(20).until(lambda d: d.current_url.rstrip("/").endswith("/versions"), message=f"Fix on {NO_VERSION!r} did not open Versions")

    version = _version(provider_api, draft, "1.0")
    text = _review(page)
    assert NO_METHOD in text and NO_VERSION not in text, f"A version without access methods shows the wrong Review items:\n{text}"
    assert "0 configured on Version 1.0" in text, f"Review does not count the access methods of Version 1.0:\n{text}"
    page.press_fix(-1)
    page.wait_with_timeout(20).until(lambda d: "/versions" in d.current_url and "access-methods" in d.current_url,
                                     message=f"Fix on {NO_METHOD!r} did not open the access methods")

    body = provider_api.gql(NEW_PROVIDER, {"i": {"versionId": version, "provider": "OPENAI", "providerModelId": "gpt-zz-auto", "isPrimary": True,
                                                 "config": {"name": "OpenAI"}}})
    provider = body["data"]["createVersionProvider"]["data"]
    assert provider, f"The API refused an OpenAI access method without a key, cannot arrange the incomplete state: {body}"
    text = _review(page)
    assert INCOMPLETE in text and NO_METHOD not in text, f"A primary access method without its key shows the wrong Review items:\n{text}"
    assert "Not ready" in text, f"Review does not mark the configuration as not ready:\n{text}"
    assert not page.publish_enabled(), "Publish AI Model is enabled with an incomplete primary access method"

    body = provider_api.gql(UPDATE_PROVIDER, {"i": {"id": int(provider["id"]), "apiKey": "key-test-not-real"}})
    assert body["data"]["updateVersionProvider"]["success"], body
    text = _review(page)
    assert INCOMPLETE not in text and NO_METHOD not in text and NO_VERSION not in text, f"A complete access method is still listed as a blocker:\n{text}"
    assert "Ready" in text and "Not ready" not in text, f"Review does not mark the configuration as ready:\n{text}"
    assert not page.publish_enabled(), "Publish AI Model is enabled while Model Information items are still missing"


@pytest.mark.timeout(600)
def test_prv_func_242f_review_edit_actions_and_previous(driver, draft, provider_api):
    page = RouteQAiModelPage(driver, timeout=30)
    _review(page)

    for label, expected in (("Edit Versions", "/versions"), ("Edit Access Methods", "access-methods"), ("Edit Model Information", "/details")):
        page.press_review_action(label)
        page.wait_with_timeout(20).until(lambda d: expected in d.current_url, message=f"{label} did not open {expected}")
        _review(page)

    page.press_fix(0)
    page.wait_with_timeout(20).until(lambda d: "/details" in d.current_url, message="Fix on the first Model Information item did not open Details")
    _review(page)
    page.click_previous("details")


@pytest.mark.timeout(600)
def test_prv_func_242g_model_website_must_be_an_http_url(driver, draft, provider_api):
    page = RouteQAiModelPage(driver, timeout=30)
    page.open_step("details")
    page.page_text()

    page.enter_website_and_leave("not a url")
    assert page.shows_message("Please enter a valid URL that includes http or https."), "A model website without http or https was not refused"
    assert (_read(provider_api, draft)["metadata"] or {}).get("modelWebsite") in (None, ""), "A refused website was still saved"

    page.enter_website_and_leave("https://example.org/zz-auto")
    page.wait_for_autosave()
    assert (_read(provider_api, draft)["metadata"] or {}).get("modelWebsite") == "https://example.org/zz-auto", \
        f"The website was not saved on model {draft}: {_read(provider_api, draft)['metadata']}"
