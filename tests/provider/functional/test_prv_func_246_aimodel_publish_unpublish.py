# tests/provider/functional/test_prv_func_246_aimodel_publish_unpublish.py
#
# A complete AI model through the UI: Model Information filled, a version with a
# Custom API access method on example.org, Review & Publish passed, Publish, then
# Unpublish from the dashboard listing. The API judges: status/isPublic and the
# public search (/api/search/aimodel/, which can lag, so each check waits). The
# access method is never called. Dev only (it writes to the search index).

import os
import re
import time
import uuid

import pytest
import requests

from pages.provider.listing_table_page import ListingTablePage
from pages.provider.route_s_aimodel_page import RouteSAiModelPage
from tests.provider.functional.test_prv_func_202_aimodel_wizard_validation import new_draft

pytestmark = pytest.mark.functional

READ = "query($m: Int!){ getAiModel(modelId:$m){ status isPublic displayName } }"
DELETE = "mutation($id: Int!){ deleteAiModel(modelId:$id){ success } }"


def _state(api, model_id):
    body = api.gql(READ, {"m": model_id})
    assert not body.get("errors"), f"getAiModel({model_id}): {body['errors']}"
    m = body["data"]["getAiModel"]
    return m["status"], m["isPublic"]


def _in_search(api_base_url, model_id, word):
    resp = requests.get(f"{api_base_url}/api/search/aimodel/", params={"query": word, "size": 50}, timeout=60)
    assert resp.status_code == 200, f"search answered {resp.status_code}"
    return any(str(r["id"]) == str(model_id) for r in resp.json()["results"])


def _wait_search(api_base_url, model_id, word, present, what, deadline=180):
    end = time.time() + deadline
    while time.time() < end:
        if _in_search(api_base_url, model_id, word) == present:
            return
        time.sleep(5)
    raise AssertionError(f"AI model {model_id}: {what}, but search still {'lacks' if present else 'lists'} it after {deadline}s ({api_base_url}/api/search/aimodel/?query={word})")


@pytest.mark.timeout(1500)
def test_prv_func_246_publish_then_unpublish_complete_model(driver, base_url, test_credentials, delete_draft_after, provider_api,
                                                            sector_name):
    api_base_url = os.environ["API_BASE_URL"].rstrip("/")
    word = f"zzauto{uuid.uuid4().hex[:8]}"
    name = f"{word} publish check"
    page = new_draft(driver, base_url, test_credentials, delete_draft_after)
    page = RouteSAiModelPage(driver, timeout=30)
    model_id = int(re.search(r"/aimodels/edit/(\d+)", driver.current_url).group(1))

    page.add_version("1.0", "Primary", "zz-auto-model", "https://example.org/zz-auto/predict")
    page.fill_required_information(name, sector_name)
    page.open_step("publish")
    text = page.page_text()
    assert page.fix_count() == 0 and "Needs attention" not in text, f"Model {model_id} is complete but Review still lists items:\n{text}"
    assert page.publish_enabled(), f"Publish AI Model is disabled for the complete model {model_id}:\n{text}"
    assert _state(provider_api, model_id) != ("ACTIVE", True), f"Model {model_id} was already published before the Publish click"

    page.press_publish_model()
    page.wait_with_timeout(60).until(lambda d: "tab=published" in d.current_url, message=f"Publishing model {model_id} never returned to the Published listing: {driver.current_url}")
    assert _state(provider_api, model_id) == ("ACTIVE", True), f"Model {model_id} is {_state(provider_api, model_id)} after Publish, expected ACTIVE and public"
    _wait_search(api_base_url, model_id, word, True, "it was published")

    table = ListingTablePage(driver)
    table.search(name)
    table.wait_for_rows(lambda r: [x["title"] for x in r] == [name], f"{name!r} is not in the listing")
    table.row_action(name, "Unpublish").answer_dialog("Unpublish")
    assert table.toast_shown("Unpublished AI model successfully"), f"No success toast after unpublishing model {model_id}"
    assert _state(provider_api, model_id) == ("REGISTERED", False), f"Model {model_id} is {_state(provider_api, model_id)} after Unpublish"
    _wait_search(api_base_url, model_id, word, False, "it was unpublished")

    assert provider_api.gql(DELETE, {"id": model_id})["data"]["deleteAiModel"]["success"], f"Could not delete model {model_id}"
    _wait_search(api_base_url, model_id, word, False, "it was deleted")
