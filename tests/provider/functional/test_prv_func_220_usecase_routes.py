# tests/provider/functional/test_prv_func_220_usecase_routes.py
#
# Every signed-in use case route opened by URL, in the individual dashboard and in
# the organisation's: the listing, the bare /edit/<id> redirect, Builder, Connect
# and Review & Publish. Each must show the draft made through the API (its title in
# the header and the title field, the dataset linked to it), the right step list and
# no error page or login redirect. The use case is deleted at teardown.

import uuid

import pytest

from pages.provider.route_i_page import RouteIPage
from tests.api.publish_ready import connect_dataset, public_dataset_id

pytestmark = pytest.mark.functional

STEPS = ["Builder", "Connect", "Review & Publish"]
OUTSIDER = 2


def _draft(provider_api, cleanup, owner):
    """A draft use case linked to one published dataset; returns (id, title, linked dataset's title)."""
    title = f"zz-auto-rt-{uuid.uuid4().hex[:8]}"
    uc_id = provider_api.create_draft("usecase", title, owner)
    cleanup.track("usecase", uc_id, owner)
    connect_dataset(provider_api.client, "UseCase", uc_id)
    dataset_id = public_dataset_id(provider_api.client)
    body = provider_api.gql("query($d: UUID!){ getDataset(datasetId:$d){ title } }", {"d": dataset_id})
    assert not body.get("errors"), f"reading the linked dataset {dataset_id} failed: {body['errors']}"
    return uc_id, title, body["data"]["getDataset"]["title"]


@pytest.mark.parametrize("scope", ["individual", "org"])
def test_prv_func_220a_every_use_case_route_shows_the_draft(
    driver, base_url, logged_in_provider, provider_api, cleanup, writable_org, scope
):
    owner = writable_org if scope == "org" else None
    uc_id, title, linked = _draft(provider_api, cleanup, owner)
    page = RouteIPage(driver)
    logged_in_provider.goto_my_dashboard()
    base = page.dashboard_base(base_url, scope, provider_api.org_slug(writable_org))
    edit = f"{base}/usecases/edit/{uc_id}"

    problems = []
    problems += page.check(f"{base}/usecases", expect=["Use Cases", title, "Draft", "1 dataset"])
    problems += page.check(edit, expect=[title] + STEPS, path=("/builder", "/connect", "/publish"))
    problems += page.check(f"{edit}/builder", expect=[title, "Basic Information", "Use Case Title"] + STEPS,
                           path="/builder", field=("Use Case Title", title))
    problems += page.check(f"{edit}/connect", expect=[title, "Datasets *", linked, "People & Organisations"] + STEPS, path="/connect")
    problems += page.check(f"{edit}/publish", expect=[title, "Use Case Overview", "Check your information"] + STEPS, path="/publish")
    assert not problems, "Use case routes in the %s dashboard:\n  %s" % (scope, "\n  ".join(problems))

