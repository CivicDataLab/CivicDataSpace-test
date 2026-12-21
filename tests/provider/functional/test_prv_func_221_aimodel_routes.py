# tests/provider/functional/test_prv_func_221_aimodel_routes.py
#
# Every signed-in AI model route, opened by URL as the draft's owner would, as an
# individual and as admin of the account's own organisation: the list, the edit
# entry point and its three steps. Each page must show what the API holds for the
# draft (its name, versions and access methods), not merely load. An account with
# no role in the organisation is refused on an edit route. The draft is made through
# the API with a zz-auto name and deleted at teardown.

import os
import re
import uuid

import pytest

from locators.provider.route_k_locators import RouteKLocators as L
from pages.home_page import HomePage
from pages.provider.route_k_page import RouteKPage
from utils.provider_api import ProviderAPI

pytestmark = pytest.mark.functional

OUTSIDER = 2
NEW_VERSION = "mutation($i: CreateAIModelVersionInput!){ createAiModelVersion(input:$i){ success data { id } } }"
NEW_PROVIDER = "mutation($i: CreateVersionProviderInput!){ createVersionProvider(input:$i){ success data { id } } }"
READ = ("query($m: Int!){ getAiModel(modelId:$m){ id displayName modelType versions { id version "
        "providers { id provider isPrimary } } } }")
DASHBOARD_PREFIX = re.compile(r"^(.*?/dashboard/[^/?#]+/[^/?#]+)")


def _draft(api, cleanup, org):
    """A draft model with versions 7.2 (the latest, with one Custom API access method) and 7.1 (none); the API's view of it."""
    title = f"zz-auto-rk-{uuid.uuid4().hex[:8]}"
    model_id = int(api.create_draft("aimodel", title, org))
    cleanup.track("aimodel", model_id, org)
    versions = {}
    for label in ("7.1", "7.2"):
        body = api.gql(NEW_VERSION, {"i": {"modelId": model_id, "version": label}}, org)
        assert body["data"]["createAiModelVersion"]["success"], f"version {label} not created on model {model_id}: {body}"
        versions[label] = body["data"]["createAiModelVersion"]["data"]["id"]
    body = api.gql(NEW_PROVIDER, {"i": {"versionId": versions["7.2"], "provider": "CUSTOM", "apiAuthType": "NONE", "isPrimary": True,
                                        "apiEndpointUrl": "https://example.org/v1"}}, org)
    assert body["data"]["createVersionProvider"]["success"], f"provider not created on model {model_id}: {body}"
    saved = api.gql(READ, {"m": model_id}, org)["data"]["getAiModel"]
    assert saved["displayName"] == title and len(saved["versions"]) == 2, f"API does not hold the draft as made: {saved}"
    return model_id, saved


def _base(driver, logged_in_provider, scope, org):
    if scope == "org":
        logged_in_provider.goto_organizations().select_org(org)
    else:
        logged_in_provider.goto_my_dashboard()
    match = DASHBOARD_PREFIX.match(driver.current_url)
    assert match, f"no dashboard URL after opening the {scope} dashboard: {driver.current_url}"
    return match.group(1)


@pytest.mark.timeout(900)
@pytest.mark.parametrize("scope", ["individual", "org"])
def test_prv_func_221a_each_aimodel_route_shows_the_drafts_own_data(
    driver, logged_in_provider, provider_api, cleanup, writable_org, scope
):
    """
    Test Case ID: test_prv_func_221a_each_aimodel_route_shows_the_drafts_own_data
    Steps:
      1. API draft with two versions and one Custom API access method
      2. Open /aimodels, /aimodels/edit/<id>, then its versions, details and publish steps by URL
      3. Each shows the draft's name and what the API holds, with no error page or login redirect
    """
    org = writable_org if scope == "org" else None
    model_id, saved = _draft(provider_api, cleanup, org)
    title = saved["displayName"]
    base = _base(driver, logged_in_provider, scope, writable_org)
    page = RouteKPage(driver)
    edit = f"{base}/aimodels/edit/{model_id}"
    version_names = [v["version"] for v in saved["versions"]]
    primary = next(p for v in saved["versions"] for p in v["providers"] if p["isPrimary"])

    page.open(f"{base}/aimodels", [title])

    page.open(edit, [title, "Versions", "Model Information", "Review & Publish"])
    landed = page.wait_for_url_path(f"/aimodels/edit/{model_id}/")
    assert re.search(r"/(versions|details|publish)$", landed), f"{edit} did not land on a step: {landed}"

    text = page.open(f"{edit}/versions", [title, *(f"Version {v}" for v in version_names), "Primary", "1 configured"])
    assert "Add Version" in text, f"{edit}/versions has no Add Version button"

    page.open(f"{edit}/details", [title, "Basic Information", "Model Name", "Usage License"])
    assert page.input_value(L.MODEL_NAME_INPUT) == title, f"{edit}/details: Model Name field is not {title!r}"

    text = page.open(f"{edit}/publish", [
        "Review & Publish", f"MODEL NAME\n{title}", "MODEL TYPE\nText Generation", "2 versions",
        "Version 7.2", "ACCESS METHODS\n1 configured on Version 7.2", "Custom API", "Publish AI Model",
    ])
    assert primary["provider"] == "CUSTOM", f"API primary access method of model {model_id} is {primary}"
    assert "Select a domain." in text, f"{edit}/publish does not block on the missing domain: {text[-600:]}"


@pytest.mark.timeout(600)
def test_prv_func_221b_outsider_is_refused_on_an_organisations_aimodel_edit_route(
    driver, base_url, provider_api, cleanup, writable_org
):
    """An account with no role in the organisation does not get its draft model's edit page or data."""
    model_id, saved = _draft(provider_api, cleanup, writable_org)
    title = saved["displayName"]
    email, password = os.getenv(f"TEST_EMAIL_{OUTSIDER}"), os.getenv(f"TEST_PASSWORD_{OUTSIDER}")
    if not (email and password):
        pytest.skip(f"TEST_EMAIL_{OUTSIDER}/TEST_PASSWORD_{OUTSIDER} not set")
    outsider = ProviderAPI(email, password)
    roles = outsider.gql("{ organizations { name } }")["data"]["organizations"]
    assert writable_org not in [o["name"] for o in roles], f"account {OUTSIDER} has a role in {writable_org}; not an outsider"

    driver.delete_all_cookies()
    home = HomePage(driver, base_url)
    home.load()
    home.go_to_login(flow="provider", email=email, password=password, reuse_session=False)
    slug = provider_api.org_slug(writable_org)
    url = f"{base_url.rstrip('/')}/dashboard/organization/{slug}/aimodels/edit/{model_id}/details"
    driver.get(url)
    page = RouteKPage(driver)
    page.wait_with_timeout(45).until(lambda d: page.failure() or title in page.body_text() or "Model Information" in page.body_text()
                                     or "Access" in page.body_text() or d.current_url != url)
    text = page.body_text()
    assert title not in text, f"outsider (account {OUTSIDER}) sees the draft's name on {url}"
    shown = [e.get_attribute("value") for e in driver.find_elements(*L.MODEL_NAME_INPUT)]
    assert title not in shown, f"outsider (account {OUTSIDER}) got the draft's name in the edit form on {url}"
    assert not any(shown), f"outsider (account {OUTSIDER}) got a filled-in model name {shown} on {url}"
    refused = outsider.gql(READ, {"m": model_id}, writable_org)
    assert not (refused.get("data") or {}).get("getAiModel"), f"the API gave outsider (account {OUTSIDER}) draft model {model_id}: {refused}"
