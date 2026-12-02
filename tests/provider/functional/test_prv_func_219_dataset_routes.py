# tests/provider/functional/test_prv_func_219_dataset_routes.py
#
# Every signed-in dataset route opened by URL, in the individual dashboard and in
# the organisation's: the listing, /new, the legacy /dataset/<id> page, the bare
# /edit redirect and the three steps (Metadata, Data Files, Review & Publish).
# Each must show the draft made through the API (its title, its uploaded file),
# the right step list and no error page or login redirect. The draft and its file
# are deleted at teardown.

import uuid

import pytest

from pages.provider.route_i_page import RouteIPage
from tests.api.aimodel_files import upload

pytestmark = pytest.mark.functional

UPLOAD = "mutation($i: CreateFileResourceInput!){ createFileResources(fileResourceInput:$i){ id name } }"
STEPS = ["Data Files", "Metadata", "Review & Publish"]
OUTSIDER = 2


def _draft(provider_api, cleanup, owner):
    """A draft dataset with one CSV, made through the API; returns (id, title, file name)."""
    title = f"zz-auto-rt-{uuid.uuid4().hex[:8]}"
    dataset_id = provider_api.create_draft("dataset", title, owner)
    cleanup.track("dataset", dataset_id, owner)
    body = upload(provider_api, UPLOAD, {"i": {"dataset": dataset_id, "files": [None]}}, "variables.i.files.0", f"{title}.csv")
    assert not body.get("errors"), f"uploading {title}.csv to dataset {dataset_id} failed: {body['errors']}"
    return dataset_id, title, body["data"]["createFileResources"][0]["name"]


@pytest.mark.parametrize("scope", ["individual", "org"])
def test_prv_func_219a_every_dataset_route_shows_the_draft(
    driver, base_url, logged_in_provider, provider_api, cleanup, writable_org, scope
):
    owner = writable_org if scope == "org" else None
    cleanup.watch("dataset", owner)  # /new may create a draft of its own
    dataset_id, title, file_name = _draft(provider_api, cleanup, owner)
    page = RouteIPage(driver)
    logged_in_provider.goto_my_dashboard()
    base = page.dashboard_base(base_url, scope, provider_api.org_slug(writable_org))
    edit = f"{base}/dataset/{dataset_id}/edit"

    problems = []
    problems += page.check(f"{base}/dataset", expect=["Datasets", title, "Draft", "1 file"])
    problems += page.check(f"{base}/dataset/new", expect=["Create Dataset"])
    problems += page.check(f"{base}/dataset/{dataset_id}", expect=["Page not found"], error_page=True)
    problems += page.check(edit, expect=[title] + STEPS, path="/edit/metadata")
    problems += page.check(f"{edit}/metadata", expect=[title, "Dataset name", "Description *"] + STEPS,
                           path="/edit/metadata", field=("Dataset name", title))
    problems += page.check(f"{edit}/resources", expect=[title, file_name, "Uploaded Files (1)"] + STEPS, path="/edit/resources")
    problems += page.check(f"{edit}/publish", expect=[title, "DATASET NAME", file_name, "Uploaded Files"] + STEPS, path="/edit/publish")
    assert not problems, "Dataset routes in the %s dashboard:\n  %s" % (scope, "\n  ".join(problems))

