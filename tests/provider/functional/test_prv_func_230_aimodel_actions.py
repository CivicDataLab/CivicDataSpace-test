# tests/provider/functional/test_prv_func_230_aimodel_actions.py
#
# The Versions step's edit and remove actions had no test: edit an access method
# (name, model id, URL, authentication, Primary), remove an access method, remove
# a version. Each is arranged through the API on a draft the test creates, done in
# the UI, and read back through getAiModel. Endpoints are example.org URLs; no
# access method is ever called.

import re

import pytest

from locators.provider.ai_models_locators import AiModelsLocators as L
from pages.provider.route_n_aimodel_actions_page import RouteNAiModelActionsPage
from tests.provider.functional.test_prv_func_202_aimodel_wizard_validation import new_draft

pytestmark = pytest.mark.functional

READ = ("query($m: Int!){ getAiModel(modelId:$m){ versions { id version providers { id isPrimary providerModelId "
        "apiEndpointUrl apiAuthType config } } } }")
NEW_VERSION = "mutation($i: CreateAIModelVersionInput!){ createAiModelVersion(input:$i){ success data { id } } }"
NEW_PROVIDER = "mutation($i: CreateVersionProviderInput!){ createVersionProvider(input:$i){ success errors { nonFieldErrors } data { id } } }"
URL_A, URL_B = "https://example.org/zz-auto/alpha", "https://example.org/zz-auto/beta"
EDITED_URL = "https://example.org/zz-auto/edited"


def _ok(body, name):
    assert not body.get("errors"), body["errors"]
    payload = body["data"][name]
    assert payload["success"], payload
    return payload["data"]["id"]


def _versions(api, model):
    body = api.gql(READ, {"m": model})
    assert not body.get("errors"), body["errors"]
    return {v["version"]: v for v in body["data"]["getAiModel"]["versions"]}


@pytest.fixture
def model(driver, base_url, test_credentials, delete_draft_after, provider_api):
    """A draft with version 1.0 holding access methods Alpha (primary) and Beta, and an empty version 2.0."""
    page = new_draft(driver, base_url, test_credentials, delete_draft_after)
    model_id = int(re.search(r"/aimodels/edit/(\d+)", driver.current_url).group(1))
    v1 = _ok(provider_api.gql(NEW_VERSION, {"i": {"modelId": model_id, "version": "1.0"}}), "createAiModelVersion")
    for name, url, primary in (("Alpha", URL_A, True), ("Beta", URL_B, False)):
        _ok(provider_api.gql(NEW_PROVIDER, {"i": {"versionId": int(v1), "provider": "CUSTOM", "providerModelId": f"zz-auto-{name.lower()}",
                                                  "apiEndpointUrl": url, "apiAuthType": "NONE", "isPrimary": primary,
                                                  "config": {"name": name}}}), "createVersionProvider")
    _ok(provider_api.gql(NEW_VERSION, {"i": {"modelId": model_id, "version": "2.0"}}), "createAiModelVersion")
    page = RouteNAiModelActionsPage(driver, timeout=30).reload_versions()
    return page, model_id


@pytest.mark.timeout(600)
def test_prv_func_230a_edit_access_method(model, provider_api):
    page, model_id = model
    page.open_version("1.0")
    page.edit_access_method(2, name="Beta renamed", model_id="zz-auto-edited", endpoint_url=EDITED_URL)

    assert page.shows_message("Provider updated successfully!"), f"No success message after saving the edit of model {model_id}"
    providers = {p["config"]["name"]: p for p in _versions(provider_api, model_id)["1.0"]["providers"]}
    assert set(providers) == {"Alpha", "Beta renamed"}, f"Model {model_id} has access methods {sorted(providers)}, expected Alpha and Beta renamed"
    edited = providers["Beta renamed"]
    assert (edited["providerModelId"], edited["apiEndpointUrl"]) == ("zz-auto-edited", EDITED_URL), f"The edit was not saved: {edited}"
    assert (providers["Alpha"]["providerModelId"], providers["Alpha"]["apiEndpointUrl"]) == ("zz-auto-alpha", URL_A), \
        f"Editing Beta changed Alpha: {providers['Alpha']}"


@pytest.mark.timeout(600)
def test_prv_func_230b_edit_to_custom_header_without_credentials_is_refused(model, provider_api):
    page, model_id = model
    page.open_version("1.0")
    page.edit_access_method(1, auth="Custom Header")
    assert page.shows_message("Header name is required.") or page.shows_message("Authentication header name is required."), \
        "Switching to Custom Header with no header name or value was not refused in the UI"
    assert {p["apiAuthType"] for p in _versions(provider_api, model_id)["1.0"]["providers"]} == {"NONE"}, \
        f"A refused edit still changed the authentication of model {model_id}"


@pytest.mark.timeout(600)
def test_prv_func_230c_set_other_access_method_primary(model, provider_api):
    page, model_id = model
    page.open_version("1.0")
    page.edit_access_method(2, primary=True)

    assert page.shows_message("Provider updated successfully!"), f"No success message after making Beta primary on model {model_id}"
    primary = {p["config"]["name"]: p["isPrimary"] for p in _versions(provider_api, model_id)["1.0"]["providers"]}
    assert primary == {"Alpha": False, "Beta": True}, f"Primary flags on model {model_id} are {primary}, expected only Beta"


@pytest.mark.timeout(600)
def test_prv_func_230d_remove_access_method(model, provider_api):
    page, model_id = model
    page.open_version("1.0")

    page.press_remove_access_method(2)
    assert '"Beta"' in page.confirmation_text(), f"The confirmation does not name the access method: {page.confirmation_text()!r}"
    page.cancel_remove()
    assert len(_versions(provider_api, model_id)["1.0"]["providers"]) == 2, "Cancel on the confirmation still removed an access method"

    page.press_remove_access_method(2).confirm_remove()
    assert page.shows_message("Provider deleted successfully!"), f"No success message after removing Beta from model {model_id}"
    names = [p["config"]["name"] for p in _versions(provider_api, model_id)["1.0"]["providers"]]
    assert names == ["Alpha"], f"Model {model_id} has access methods {names} after removing Beta, expected only Alpha"


@pytest.mark.timeout(600)
def test_prv_func_230e_remove_version(model, provider_api):
    page, model_id = model
    page.press_remove_version("2.0")
    assert "Version 2.0 will be removed" in page.confirmation_text(), f"The confirmation does not name the version: {page.confirmation_text()!r}"
    page.cancel_remove()
    assert set(_versions(provider_api, model_id)) == {"1.0", "2.0"}, "Cancel on the confirmation still removed a version"

    page.press_remove_version("2.0").confirm_remove()
    assert page.shows_message("Version removed"), f"No success message after removing version 2.0 of model {model_id}"
    assert set(_versions(provider_api, model_id)) == {"1.0"}, f"Model {model_id} still has versions {sorted(_versions(provider_api, model_id))}"
    assert page.listed_versions() and not any("2.0" in v for v in page.listed_versions()), f"The page still lists version 2.0: {page.listed_versions()}"
