# tests/provider/functional/test_prv_func_218_dataset_column_descriptions.py
#
# Dataset Resources step, a data file's details sheet (View): the Columns list
# is the file's data dictionary. A description typed for one column is saved
# when the box is left, read back through resourceById, shown again after a
# reload, and leaves the other columns alone (test_api_095 covers the
# mutation). The draft dataset and its CSV are made through the API in the
# account's own org; deleting the dataset at teardown removes the file.

import uuid

import pytest

from pages.provider.create_dataset_page import CreateDatasetPage
from tests.api.aimodel_files import upload

pytestmark = pytest.mark.functional

UPLOAD = "mutation($i: CreateFileResourceInput!){ createFileResources(fileResourceInput:$i){ id name } }"
SCHEMA = "query($r: UUID!){ resourceById(resourceId:$r){ schema { id fieldName format description } } }"


def _schema(provider_api, resource_id):
    body = provider_api.gql(SCHEMA, {"r": resource_id})
    assert not body.get("errors"), f"resourceById({resource_id}) failed: {body['errors']}"
    return {c["fieldName"]: c for c in body["data"]["resourceById"]["schema"]}


def test_prv_func_218_column_description_is_saved(driver, base_url, logged_in_provider, provider_api, cleanup, writable_org):
    stem = f"zz-auto-dd-{uuid.uuid4().hex[:8]}"
    dataset_id = provider_api.create_draft("dataset", stem, writable_org)
    cleanup.track("dataset", dataset_id, writable_org)
    body = upload(provider_api, UPLOAD, {"i": {"dataset": dataset_id, "files": [None]}}, "variables.i.files.0", f"{stem}.csv")
    assert not body.get("errors"), f"uploading {stem}.csv to dataset {dataset_id} failed: {body['errors']}"
    resource = body["data"]["createFileResources"][0]
    before = _schema(provider_api, resource["id"])
    assert "year" in before, f"resource {resource['id']} has no 'year' column to describe: {sorted(before)}"
    year_id = before["year"]["id"]
    text = f"{stem} year of the reading"

    driver.get(f"{base_url}/dashboard/organization/{provider_api.org_slug(writable_org)}/dataset/{dataset_id}/edit/resources")
    page = CreateDatasetPage(driver)
    page.open_file_columns(resource["name"], year_id)
    page.describe_column(year_id, text)

    expected = {**before, "year": {**before["year"], "description": text}}
    seen = []
    try:
        page.wait_with_timeout(20).until(lambda d: seen.append(_schema(provider_api, resource["id"])) or seen[-1] == expected)
    except Exception:
        pass
    wrong = {n: (seen[-1].get(n), expected[n]) for n in expected if seen[-1].get(n) != expected[n]}
    assert not wrong, f"resource {resource['id']}: describing column year (field {year_id}) left (stored, expected) {wrong}"

    # A reload with ?id= in the URL opens the sheet by itself, so start from the plain step.
    driver.get(driver.current_url.split("?")[0])
    page.open_file_columns(resource["name"], year_id)
    assert page.column_description(year_id) == text, (
        f"resource {resource['id']}: column year reads {page.column_description(year_id)!r} after a reload")
