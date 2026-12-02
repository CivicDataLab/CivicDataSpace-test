# tests/provider/functional/test_prv_func_232_dataset_file_rename_delete.py
#
# Dataset editor, Resources step: a data file's Rename and Delete actions. The
# dataset and two CSVs are made through the API in the account's own org (101
# deletes through the UI and reads the list back; here the stored resources are the
# judge). Deleting the dataset at teardown removes the files.

import uuid

import pytest

from pages.provider.create_dataset_page import CreateDatasetPage
from pages.provider.route_o_dataset_files_page import DatasetFilesPage
from tests.api.aimodel_files import upload

pytestmark = pytest.mark.functional

UPLOAD = "mutation($i: CreateFileResourceInput!){ createFileResources(fileResourceInput:$i){ id name } }"
READ = "query($r: UUID!){ resourceById(resourceId:$r){ id name } }"


def _name(api, resource_id):
    body = api.gql(READ, {"r": resource_id})
    return ((body.get("data") or {}).get("resourceById") or {}).get("name")


def _wait(page, check, what):
    seen = []
    try:
        page.wait_with_timeout(20).until(lambda d: seen.append(check()) or seen[-1][0])
    except Exception:
        pass
    assert seen and seen[-1][0], f"{what}: {seen[-1:]}"


def test_prv_func_232_rename_and_delete_a_data_file(driver, base_url, logged_in_provider, provider_api, cleanup, writable_org):
    stem = f"zz-auto-fi-{uuid.uuid4().hex[:8]}"
    ds = provider_api.create_draft("dataset", stem, writable_org)
    cleanup.track("dataset", ds, writable_org)
    made = {}
    for label in ("keep", "drop"):
        body = upload(provider_api, UPLOAD, {"i": {"dataset": ds, "files": [None]}}, "variables.i.files.0", f"{stem}-{label}.csv")
        assert not body.get("errors"), f"uploading {label} to dataset {ds} failed: {body['errors']}"
        made[label] = body["data"]["createFileResources"][0]
    keep, drop = made["keep"], made["drop"]

    driver.get(f"{base_url}/dashboard/organization/{provider_api.org_slug(writable_org)}/dataset/{ds}/edit/resources")
    files = DatasetFilesPage(driver)
    files.wait_for_name(keep["name"]).wait_for_name(drop["name"])

    renamed = f"{stem}-renamed"
    files.rename(keep["name"], renamed)
    _wait(files, lambda: ((n := _name(provider_api, keep["id"])) == renamed, n),
          f"dataset {ds}: after renaming resource {keep['id']} to {renamed!r} the API holds")

    CreateDatasetPage(driver).delete_file(drop["name"])
    _wait(files, lambda: (_name(provider_api, drop["id"]) is None, _name(provider_api, drop["id"])),
          f"dataset {ds}: resource {drop['id']} is still stored after Delete File")
    assert _name(provider_api, keep["id"]) == renamed, f"dataset {ds}: deleting {drop['id']} changed resource {keep['id']}"
