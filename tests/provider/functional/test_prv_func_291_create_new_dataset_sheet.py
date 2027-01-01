# tests/provider/functional/test_prv_func_291_create_new_dataset_sheet.py
#
# The Add Dataset sheet, opened from a use case's Connect step ("+ Create New
# Dataset") and from a collaborative's Content step: an empty save names every
# required field and creates nothing; a filled save makes a dataset of the same
# organization with the typed details and its file, and links it to the record.
# The dataset is a draft, except from the Resources card (DataSpaceFrontend#604):
# that one publishes it, so it also asks for a file and a tag. The API is the judge.
# Records are made through the API in the account's own org; the record and the
# dataset the sheet linked are deleted at teardown.

import uuid

import pytest

from pages.provider.create_collaborative_page import CreateCollaborativePage
from pages.provider.create_usecase_page import CreateUsecasePage
from tests.api import collaborative_links as links

pytestmark = pytest.mark.functional

# kind -> (page, step, read field)
CASES = {
    "usecase": (CreateUsecasePage, "usecases/edit/{id}/connect", "useCase"),
    "collaborative": (CreateCollaborativePage, "collaboratives/edit/{id}/content", "collaborative"),
}
REQUIRED = ["Dataset name is required", "Description is required", "Sector is required",
            "Access type is required", "License is required"]
REQUIRED_TO_PUBLISH = ["Tags are required", "Add at least one file, or import a dataset."]
LICENSE = "CC BY 4.0 (Attribution)"
DATASET = """query($id: UUID!){ getDataset(datasetId:$id){ title description status license accessType
  organization { id } sectors { name } tags { value } resources { id } } }"""


@pytest.fixture
def opened(request, driver, base_url, logged_in_provider, provider_api, cleanup, writable_org):
    """(kind, record id, page) with the record's step open and the Add Dataset sheet showing."""
    kind = request.param
    page_class, path, _ = CASES[kind]
    record_id = provider_api.create_draft(kind, f"zz-auto-newds-{uuid.uuid4().hex[:8]}", writable_org)
    cleanup.track(kind, record_id, writable_org)
    driver.get(f"{base_url}/dashboard/organization/{provider_api.org_slug(writable_org)}/{path.format(id=record_id)}")
    page = page_class(driver)
    page.wait_for_editor()
    page.open_new_dataset_sheet()
    return kind, record_id, page


def publishes(page):
    """Whether the sheet was opened from the Resources card, which publishes what it makes."""
    return isinstance(page, CreateCollaborativePage) and page.has_resources_card()


def linked(api, kind, record_id):
    field = CASES[kind][2]
    body = api.gql("query($id: ID!){ %s(pk:$id){ datasets { id } } }" % field, {"id": record_id})
    assert not body.get("errors"), f"reading {kind} {record_id} failed: {body['errors']}"
    return [str(d["id"]) for d in body["data"][field]["datasets"]]


@pytest.mark.parametrize("opened", list(CASES), indirect=True)
def test_prv_func_291a_empty_save_names_every_required_field(opened, provider_api):
    kind, record_id, page = opened
    required = REQUIRED + (REQUIRED_TO_PUBLISH if publishes(page) else [])
    page.save_new_dataset()
    text = page.wait_with_timeout(10).until(
        lambda d: (t := page.new_dataset_sheet_text()) and REQUIRED[-1] in t and t, message="no field errors shown")
    missing = [m for m in required if m not in text]
    assert not missing, f"{kind} {record_id}: the empty Add Dataset sheet did not say {missing}: {text[:400]!r}"
    assert linked(provider_api, kind, record_id) == [], f"{kind} {record_id}: an empty save linked a dataset"


@pytest.mark.parametrize("opened", list(CASES), indirect=True)
def test_prv_func_291b_filled_save_creates_and_links_a_dataset(opened, provider_api, cleanup, writable_org, sector_name,
                                                              sample_csv_path):
    kind, record_id, page = opened
    to_publish = publishes(page)
    name, description = f"zz-auto-sheet-{uuid.uuid4().hex[:8]}", "zz-auto dataset made from the Add Dataset sheet"
    page.fill_new_dataset(name, description, sector_name, LICENSE, sample_csv_path).save_new_dataset()
    page.wait_new_dataset_sheet_closed()

    ids = page.wait_with_timeout(20).until(lambda d: linked(provider_api, kind, record_id) or False,
                                           message=f"{kind} {record_id} links no dataset after the sheet saved")
    for dataset_id in ids:
        cleanup.track("dataset", dataset_id, writable_org)
    assert len(ids) == 1, f"{kind} {record_id} links {ids} after creating one dataset from the sheet"
    body = provider_api.gql(DATASET, {"id": ids[0]})
    if to_publish:
        links.switch(provider_api, "dataset", ids[0], publish=False)  # DataSpaceBackend#396
    assert not body.get("errors"), f"reading dataset {ids[0]} failed: {body['errors']}"
    ds = body["data"]["getDataset"]
    got = {"title": ds["title"], "description": ds["description"], "status": ds["status"],
           "license": ds["license"], "accessType": ds["accessType"],
           "organization": str((ds["organization"] or {}).get("id")), "sectors": [s["name"] for s in ds["sectors"]],
           "tags": [t["value"] for t in ds["tags"]], "files": len(ds["resources"])}
    want = {"title": name, "description": description, "status": "PUBLISHED" if to_publish else "DRAFT",
            "license": "CC_BY_4_0_ATTRIBUTION", "accessType": "PUBLIC",
            "organization": str(links.orgs(provider_api)[writable_org]), "sectors": [sector_name],
            "tags": ["Finance"] if to_publish else [], "files": 1}
    assert got == want, f"{kind} {record_id}: dataset {ids[0]} made by the sheet holds {got}, expected {want}"
