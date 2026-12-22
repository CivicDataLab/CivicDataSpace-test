# tests/provider/functional/test_prv_func_236_aimodel_remove_version.py
#
# AI model editor, Versions step: "Remove Version N" asks to confirm (Cancel keeps
# it), removes the version after Remove, and "Remove access method N" in a version's
# sheet does the same for one access method. The model, two versions and two
# access methods come from the API (test_api_096 covers the mutations) and are read
# back through getAiModel. The model is deleted at teardown.

import uuid

import pytest

from pages.provider.route_o_aimodel_versions_page import AIModelVersionsPage

pytestmark = pytest.mark.functional

NEW_VERSION = "mutation($i: CreateAIModelVersionInput!){ createAiModelVersion(input:$i){ success data { id } } }"
NEW_PROVIDER = "mutation($i: CreateVersionProviderInput!){ createVersionProvider(input:$i){ success errors { nonFieldErrors } data { id } } }"
READ = "query($m: Int!){ getAiModel(modelId:$m){ versions { id version providers { id } } } }"


def _ok(body, field):
    assert not body.get("errors") and body["data"][field]["success"], f"{field}: {body}"
    return body["data"][field]["data"]["id"]


def _versions(api, model):
    body = api.gql(READ, {"m": model})
    assert not body.get("errors"), f"getAiModel({model}) failed: {body['errors']}"
    return {v["version"]: (v["id"], sorted(p["id"] for p in v["providers"])) for v in body["data"]["getAiModel"]["versions"]}


def _wait(page, api, model, check, what):
    seen = []
    try:
        page.wait_with_timeout(20).until(lambda d: seen.append(_versions(api, model)) or check(seen[-1]))
    except Exception:
        pass
    assert seen and check(seen[-1]), f"model {model}: after {what} the API holds {seen[-1:]}"


def test_prv_func_236_remove_a_version_and_an_access_method(driver, base_url, logged_in_provider, provider_api, cleanup, writable_org):
    model = int(provider_api.create_draft("aimodel", f"zz-auto-ver-{uuid.uuid4().hex[:8]}", writable_org))
    cleanup.track("aimodel", model, writable_org)
    org = provider_api.org_slug(writable_org)
    v1 = _ok(provider_api.gql(NEW_VERSION, {"i": {"modelId": model, "version": "1.0"}}, org), "createAiModelVersion")
    _ok(provider_api.gql(NEW_VERSION, {"i": {"modelId": model, "version": "2.0"}}, org), "createAiModelVersion")
    for primary in (True, False):
        _ok(provider_api.gql(NEW_PROVIDER, {"i": {"versionId": v1, "provider": "CUSTOM", "apiAuthType": "NONE", "isPrimary": primary,
                                                  "apiEndpointUrl": "https://example.org/v1"}}, org), "createVersionProvider")
    start = _versions(provider_api, model)
    assert set(start) == {"1.0", "2.0"} and len(start["1.0"][1]) == 2, f"model {model} did not start with two versions and two providers: {start}"

    driver.get(f"{base_url}/dashboard/organization/{org}/aimodels/edit/{model}/versions")
    page = AIModelVersionsPage(driver)
    assert page.version_listed("2.0", timeout=30), f"model {model}: version 2.0 is not listed"

    page.press("Remove Version 2.0")
    assert "Remove version?" in page.alert_text() and "Version 2.0" in page.alert_text(), f"The dialog says {page.alert_text()!r}"
    page.answer_alert("Cancel")
    assert set(_versions(provider_api, model)) == {"1.0", "2.0"}, f"Cancel removed a version of model {model}"
    page.press("Remove Version 2.0").answer_alert("Remove")
    _wait(page, provider_api, model, lambda v: set(v) == {"1.0"}, "removing version 2.0")

    page.press("Edit Version 1.0")
    page.press("Remove access method 2")
    assert "Remove access method?" in page.alert_text(), f"The dialog says {page.alert_text()!r}"
    page.answer_alert("Remove")
    _wait(page, provider_api, model, lambda v: set(v) == {"1.0"} and len(v["1.0"][1]) == 1, "removing one access method")
