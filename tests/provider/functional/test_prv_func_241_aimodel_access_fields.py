# tests/provider/functional/test_prv_func_241_aimodel_access_fields.py
#
# Access method form fields on an existing version: the authentication types
# (Bearer, API key in a header or the query, Custom Header), timeout, request
# template, response path, each provider besides Custom API, and the refusals
# for invalid input. Arranged through the API on a draft the test creates, done
# in the UI, read back through getAiModel. Only example.org URLs and fake keys;
# no access method is ever called.

import re

import pytest

from locators.provider.ai_models_locators import AiModelsLocators as L
from pages.provider.route_q_aimodel_page import RouteQAiModelPage
from tests.provider.functional.test_prv_func_202_aimodel_wizard_validation import new_draft

pytestmark = pytest.mark.functional

READ = ("query($m: Int!){ getAiModel(modelId:$m){ versions { id version providers { id provider isPrimary providerModelId "
        "apiEndpointUrl apiAuthType apiAuthHeaderName apiKeyPrefix apiTimeoutSeconds apiRequestTemplate apiResponsePath config } } } }")
NEW_VERSION = "mutation($i: CreateAIModelVersionInput!){ createAiModelVersion(input:$i){ success data { id } } }"
URL = "https://example.org/zz-auto/predict"
FAKE_KEY = "key-test-not-real"


def _providers(api, model):
    body = api.gql(READ, {"m": model})
    assert not body.get("errors"), body["errors"]
    versions = body["data"]["getAiModel"]["versions"]
    assert len(versions) == 1, f"Model {model} has versions {[v['version'] for v in versions]}, expected only 1.0"
    return {(p["config"] or {}).get("name"): p for p in versions[0]["providers"]}


@pytest.fixture
def model(driver, base_url, test_credentials, delete_draft_after, provider_api):
    """A draft with an empty version 1.0, open on the Versions step."""
    new_draft(driver, base_url, test_credentials, delete_draft_after)
    model_id = int(re.search(r"/aimodels/edit/(\d+)", driver.current_url).group(1))
    body = provider_api.gql(NEW_VERSION, {"i": {"modelId": model_id, "version": "1.0"}})
    assert body["data"]["createAiModelVersion"]["success"], body
    page = RouteQAiModelPage(driver, timeout=30).reload_versions()
    page.open_version_sheet_of("1.0")
    return page, model_id


@pytest.mark.timeout(900)
def test_prv_func_241a_authentication_types_are_saved(model, provider_api):
    page, model_id = model
    common = {"providerModelId": "zz-auto-model", "apiEndpointUrl": URL}
    page.add_access_method("Custom API", {"accessName": "Bearer", **common, "apiKey": FAKE_KEY}, auth="Bearer Token")
    page.add_access_method("Custom API", {"accessName": "KeyHeader", **common, "apiAuthHeaderName": "X-Zz-Key", "apiKey": FAKE_KEY},
                           auth="API Key", key_location="Header")
    page.add_access_method("Custom API", {"accessName": "KeyQuery", **common, "apiAuthHeaderName": "zz_key", "apiKey": FAKE_KEY},
                           auth="API Key", key_location="Query Parameter")
    page.add_access_method("Custom API", {"accessName": "Header", **common, "apiAuthHeaderName": "X-Zz-Auth", "apiKey": FAKE_KEY},
                           auth="Custom Header")

    saved = _providers(provider_api, model_id)
    assert set(saved) == {"Bearer", "KeyHeader", "KeyQuery", "Header"}, f"Model {model_id} has access methods {sorted(saved)}"
    got = {n: (p["apiAuthType"], p["apiAuthHeaderName"], (p["config"] or {}).get("apiKeyLocation")) for n, p in saved.items()}
    assert got == {
        "Bearer": ("BEARER", "Authorization", None),
        "KeyHeader": ("API_KEY", "X-Zz-Key", "header"),
        "KeyQuery": ("API_KEY", "zz_key", "query"),
        "Header": ("CUSTOM", "X-Zz-Auth", None),
    }, f"Saved authentication of model {model_id} is {got}"
    assert saved["Bearer"]["apiKeyPrefix"] == "Bearer", f"Bearer prefix saved as {saved['Bearer']['apiKeyPrefix']!r}"
    assert all(p["apiEndpointUrl"] == URL for p in saved.values()), f"Endpoints saved as {[p['apiEndpointUrl'] for p in saved.values()]}"


@pytest.mark.timeout(600)
def test_prv_func_241b_timeout_template_and_response_path_are_saved(model, provider_api):
    page, model_id = model
    page.add_access_method("Custom API", {"accessName": "Tuned", "providerModelId": "zz-auto-model", "apiEndpointUrl": URL,
                                          "apiTimeoutSeconds": "45", "apiRequestTemplate": '{"input": "{prompt}"}',
                                          "apiResponsePath": "choices[0].message.content"})
    saved = _providers(provider_api, model_id)["Tuned"]
    assert saved["apiTimeoutSeconds"] == 45, f"Timeout saved as {saved['apiTimeoutSeconds']}, expected 45"
    assert saved["apiRequestTemplate"] == {"input": "{prompt}"}, f"Request template saved as {saved['apiRequestTemplate']!r}"
    assert saved["apiResponsePath"] == "choices[0].message.content", f"Response path saved as {saved['apiResponsePath']!r}"
    assert saved["apiAuthType"] == "NONE", f"A method with authentication None saved {saved['apiAuthType']}"


@pytest.mark.timeout(900)
def test_prv_func_241c_other_providers_save_their_fields(model, provider_api):
    page, model_id = model
    page.add_access_method("OpenAI", {"accessName": "OpenAI", "providerModelId": "gpt-zz-auto", "apiKey": FAKE_KEY})
    page.add_access_method("Together AI", {"accessName": "Together", "providerModelId": "zz-auto/together", "apiKey": FAKE_KEY})
    page.add_access_method("Replicate", {"accessName": "Replicate", "providerModelId": "zz-auto/replicate", "apiKey": FAKE_KEY})

    saved = _providers(provider_api, model_id)
    got = {n: (p["provider"], p["providerModelId"], p["apiEndpointUrl"]) for n, p in saved.items()}
    assert got == {
        "OpenAI": ("OPENAI", "gpt-zz-auto", None),
        "Together": ("LLAMA_TOGETHER", "zz-auto/together", None),
        "Replicate": ("LLAMA_REPLICATE", "zz-auto/replicate", None),
    }, f"Saved providers of model {model_id} are {got}"
    assert sum(p["isPrimary"] for p in saved.values()) == 1, f"Primary flags: { {n: p['isPrimary'] for n, p in saved.items()} }"


# (provider, auth, fields, message). Each is refused in the form and saves nothing.
REFUSALS = [
    ("Custom API", "Bearer Token", {"providerModelId": "m", "apiEndpointUrl": URL, "apiKey": ""}, "Bearer token is required."),
    ("Custom API", "API Key", {"providerModelId": "m", "apiEndpointUrl": URL, "apiKey": FAKE_KEY}, "Header or parameter name is required."),
    ("Custom API", "Custom Header", {"providerModelId": "m", "apiEndpointUrl": URL, "apiAuthHeaderName": "X-Zz-Auth"}, "Header value is required."),
    ("Custom API", "None", {"providerModelId": "m", "apiEndpointUrl": URL, "apiRequestTemplate": "{not json"},
     "Invalid JSON in Request Body Template."),
    ("Custom API", "None", {"providerModelId": "m", "apiEndpointUrl": "ftp://example.org/zz-auto"}, "Endpoint URL must use HTTP or HTTPS protocol."),
    ("OpenAI", None, {"providerModelId": "gpt-zz-auto"}, "API key is required for the selected provider."),
    ("Together AI", None, {"providerModelId": "zz-auto/together"}, "API key is required for the selected provider."),
    ("Replicate", None, {"providerModelId": "zz-auto/replicate"}, "API key is required for the selected provider."),
    ("Ollama", None, {"providerModelId": "llama-zz-auto", "apiEndpointUrl": "ftp://example.org/zz-auto"},
     "Endpoint URL must use HTTP or HTTPS protocol."),
]


@pytest.mark.timeout(900)
def test_prv_func_241d_invalid_access_forms_are_refused(model, provider_api):
    page, model_id = model
    page.open_new_access_form("Custom API")
    for provider, auth, fields, message in REFUSALS:
        if not page.is_access_form_open():
            page.open_new_access_form(provider)
        page.pick_sheet_option(L.PROVIDER_TYPE_SELECT, provider)
        page.fill_access_form({"accessName": "zz-auto-refused", **fields}, auth=auth)
        page.press_add_access_method()
        assert page.shows_message(message), f"{provider} / {auth}: no {message!r} after Add Access Method"
        assert page.is_access_form_open(), f"{provider} / {auth}: the form closed on input that was refused"
    assert _providers(provider_api, model_id) == {}, f"Refused forms still saved access methods on model {model_id}"


@pytest.mark.timeout(600)
def test_prv_func_241e_ollama_is_added_without_an_api_key(model, provider_api):
    """The form says Ollama needs no key, but sends Bearer as its authentication, which the backend refuses without one."""
    page, model_id = model
    page.add_access_method("Ollama", {"accessName": "Ollama", "providerModelId": "llama-zz-auto", "apiEndpointUrl": URL})
    saved = _providers(provider_api, model_id)["Ollama"]
    assert (saved["provider"], saved["providerModelId"], saved["apiEndpointUrl"]) == ("LLAMA_OLLAMA", "llama-zz-auto", URL)
