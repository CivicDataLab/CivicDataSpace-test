# tests/provider/functional/test_prv_func_247_aimodel_info_fields.py
#
# AI model Model Information fields that had no test: Model Name, Model Type,
# Target Users, Tags and Geography autosave, and the wizard header's title edit
# with its "AI Model updated successfully" toast. Done in the UI on a draft the
# test creates, read back through getAiModel. Nothing is published or called.

import re
import uuid

import pytest

from pages.provider.route_s_aimodel_page import RouteSAiModelPage
from tests.provider.functional.test_prv_func_202_aimodel_wizard_validation import new_draft

pytestmark = pytest.mark.functional

READ = ("query($m: Int!){ getAiModel(modelId:$m){ displayName modelType metadata tags { value } geographies { name } } }")


def _read(api, model):
    body = api.gql(READ, {"m": model})
    assert not body.get("errors"), f"getAiModel({model}): {body['errors']}"
    return body["data"]["getAiModel"]


@pytest.fixture
def draft(driver, base_url, test_credentials, delete_draft_after):
    new_draft(driver, base_url, test_credentials, delete_draft_after)
    return RouteSAiModelPage(driver, timeout=30), int(re.search(r"/aimodels/edit/(\d+)", driver.current_url).group(1))


@pytest.mark.timeout(900)
def test_prv_func_247a_information_fields_are_saved(draft, provider_api):
    page, model_id = draft
    name = f"zz-auto-info-{uuid.uuid4().hex[:6]}"
    page.go_to_details()
    page.enter_model_name(name)
    page.set_model_type("Summarization")
    page.wait_for_autosave()
    page.pick_target_user("Researchers")
    page.wait_for_autosave()
    page.select_tags(["zz-auto"])
    page.wait_for_autosave()
    page.select_geography("India")
    page.wait_for_autosave()

    saved = _read(provider_api, model_id)
    assert saved["displayName"] == name, f"Model {model_id} name saved as {saved['displayName']!r}, expected {name!r}"
    assert saved["modelType"] == "SUMMARIZATION", f"Model {model_id} type saved as {saved['modelType']}, expected SUMMARIZATION"
    assert (saved["metadata"] or {}).get("targetUsers") == "Researchers", f"Target Users saved as {(saved['metadata'] or {}).get('targetUsers')!r}"
    assert [t["value"] for t in saved["tags"]] == ["zz-auto"], f"Tags saved as {saved['tags']}"
    assert [g["name"] for g in saved["geographies"]] == ["India"], f"Geography saved as {saved['geographies']}"

    page.reload()
    page.page_text()
    assert page.get_model_name_value() == name, f"After a reload the name reads {page.get_model_name_value()!r}"
    assert page.model_type_shown() == "Summarization", f"After a reload the type reads {page.model_type_shown()!r}"
    assert page.selected_chips("Tags") == ["zz-auto"], f"After a reload Tags read {page.selected_chips('Tags')}"
    assert page.selected_chips("Geography") == ["India"], f"After a reload Geography reads {page.selected_chips('Geography')}"


@pytest.mark.timeout(900)
def test_prv_func_247b_header_title_edit(draft, provider_api):
    page, model_id = draft
    page.open_step("versions")
    first, second = f"zz-auto-title-{uuid.uuid4().hex[:6]}", f"zz-auto-title-{uuid.uuid4().hex[:6]}"

    page.edit_header_title(first)
    assert page.shows_message("AI Model updated successfully"), f"No success toast after saving the title of model {model_id}"
    assert _read(provider_api, model_id)["displayName"] == first, f"Model {model_id} title saved as {_read(provider_api, model_id)['displayName']!r}"
    page.wait_for_header_title(first)

    page.edit_header_title(second, save_with_button=False)
    page.wait_with_timeout(20).until(lambda d: _read(provider_api, model_id)["displayName"] == second,
                                     message=f"Leaving the title box did not save {second!r} on model {model_id}")
    page.wait_for_header_title(second)
