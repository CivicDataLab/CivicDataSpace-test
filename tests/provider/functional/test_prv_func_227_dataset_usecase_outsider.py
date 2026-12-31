# tests/provider/functional/test_prv_func_227_dataset_usecase_outsider.py
#
# An account with no role in the organization must be refused the organization's
# dataset metadata editor and use case builder. The org's admin opens the same URL
# first and must get the form (so a changed selector cannot pass the outsider check).
# Known failure: DataSpaceFrontend#574. Drafts are deleted at teardown.

import pytest

from pages.provider.route_i_page import RouteIPage
from tests.provider.functional.test_prv_func_219_dataset_routes import _draft as dataset_draft
from tests.provider.functional.test_prv_func_220_usecase_routes import _draft as usecase_draft

pytestmark = pytest.mark.functional


def test_prv_func_227a_dataset_editor_is_refused_to_an_account_with_no_role(
    driver, base_url, logged_in_provider, provider_api, cleanup, writable_org, outsider
):
    dataset_id, title, file_name = dataset_draft(provider_api, cleanup, writable_org)
    page = RouteIPage(driver)
    url = f"{page.dashboard_base(base_url, 'org', provider_api.org_slug(writable_org))}/dataset/{dataset_id}/edit/metadata"
    page.open(url, expect=["Dataset name"])
    assert page.field_value("Dataset name") == title, f"{url}: the org's own admin did not get the editor holding {title!r}"

    page.sign_in_as(base_url, outsider)
    text = page.open(url, expect=["Dataset name"], timeout=20)
    shown = [s for s in (title, file_name, "Description *", "Dataset name") if s in text]
    assert not shown, f"account {outsider} (no role in {writable_org}) was given the dataset editor {shown} at {url}: {text[:300]!r}"
    assert page.field_value("Dataset name", timeout=3) != title, f"{url}: account {outsider}'s form holds the draft's title"


def test_prv_func_227b_use_case_builder_is_refused_to_an_account_with_no_role(
    driver, base_url, logged_in_provider, provider_api, cleanup, writable_org, outsider
):
    uc_id, title, _ = usecase_draft(provider_api, cleanup, writable_org)
    page = RouteIPage(driver)
    url = f"{page.dashboard_base(base_url, 'org', provider_api.org_slug(writable_org))}/usecases/edit/{uc_id}/builder"
    page.open(url, expect=["Use Case Title"])
    assert page.field_value("Use Case Title") == title, f"{url}: the org's own admin did not get the builder holding {title!r}"

    page.sign_in_as(base_url, outsider)
    text = page.open(url, expect=["Use Case Title"], timeout=20)
    shown = [s for s in (title, "Basic Information", "Use Case Title") if s in text]
    assert not shown, f"account {outsider} (no role in {writable_org}) was given the use case builder {shown} at {url}: {text[:300]!r}"
    assert page.field_value("Use Case Title", timeout=3) != title, f"{url}: account {outsider}'s form holds the draft's title"
