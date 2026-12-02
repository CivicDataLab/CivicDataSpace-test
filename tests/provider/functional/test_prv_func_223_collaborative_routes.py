# tests/provider/functional/test_prv_func_223_collaborative_routes.py
#
# Every signed-in collaborative route, opened by URL as the signed-in user in the
# individual dashboard and in the account's own organization: each editor step
# shows what the API holds for the draft (title, slug, summary, sector, the linked
# dataset and use case, the contributor and the partner organization), the legacy
# step URLs (assign, contributors, details, metadata, usecases) land on the step that
# replaced them.
# The drafts are made through the API (zz-auto) and deleted at teardown.

import uuid

import pytest

from pages.provider.route_j_page import RouteJPage
from tests.api import publish_ready as PR

pytestmark = pytest.mark.functional

READ = ("query($id: ID!){ collaborative(pk:$id){ title slug summary sectors { name } contributors { id fullName } "
        "partnerOrganizations { id name } datasets { id title } useCases { id title } } }")
ADD_CONTRIBUTOR = "mutation($c: String!, $u: ID!){ addContributorToCollaborative(collaborativeId: $c, userId: $u){ __typename } }"
ADD_PARTNER = "mutation($c: String!, $o: ID!){ addPartnerOrganizationToCollaborative(collaborativeId: $c, organizationId: $o){ __typename } }"
ADD_USE_CASE = "mutation($c: String!, $u: String!){ addUsecaseToCollaborative(collaborativeId: $c, usecaseId: $u){ __typename } }"
ADD_DATASET = "mutation($c: String!, $d: UUID!){ addDatasetToCollaborative(collaborativeId: $c, datasetId: $d){ __typename } }"
REDIRECTS = {"assign": "/content", "usecases": "/content", "contributors": "/people", "details": "/about", "metadata": "/about"}


def _seed(provider_api, cleanup, org):
    """A complete collaborative in `org` (None = individual) and what the API says it holds."""
    title = f"zz-auto-co-routes-{uuid.uuid4().hex[:8]}"
    cid = provider_api.create_draft("collaborative", title, org)
    cleanup.track("collaborative", cid, org)
    PR.make_collaborative_publishable(provider_api.client, cid)
    me = provider_api.gql("{ me { id organizationMemberships { organization { id name } } } }")["data"]["me"]
    my_org = next(m["organization"]["id"] for m in me["organizationMemberships"])
    use_case = provider_api.gql("{ publishedUseCases { id } }")["data"]["publishedUseCases"][0]["id"]
    for query, variables in ((ADD_CONTRIBUTOR, {"c": cid, "u": me["id"]}), (ADD_PARTNER, {"c": cid, "o": my_org}),
                             (ADD_USE_CASE, {"c": cid, "u": use_case})):
        body = provider_api.gql(query, variables, org=provider_api.org_slug(org) if org else None)
        assert not body.get("errors"), f"seeding collaborative {cid}: {variables} refused: {body['errors']}"
    body = provider_api.gql(READ, {"id": cid}, org=provider_api.org_slug(org) if org else None)
    assert not body.get("errors"), f"reading collaborative {cid}: {body['errors']}"
    return cid, title, body["data"]["collaborative"]


@pytest.mark.parametrize("scope", ["individual", "organization"])
def test_prv_func_223a_every_route_shows_the_draft(driver, base_url, logged_in_provider, provider_api, cleanup,
                                                  writable_org, scope):
    org = writable_org if scope == "organization" else None
    cid, title, saved = _seed(provider_api, cleanup, org)
    page = RouteJPage(driver)
    page.ENTITY = "Collaborative"
    base = f"{base_url}/dashboard/organization/{provider_api.org_slug(org)}" if org else page.individual_base(logged_in_provider)
    edit = f"{base}/collaboratives/edit/{cid}"
    who = f"collaborative {cid} ({scope})"
    assert saved["contributors"] and saved["partnerOrganizations"] and saved["datasets"] and saved["useCases"] and saved["sectors"], (
        f"{who}: the API did not keep what was seeded: {saved}")

    about = page.open(f"{edit}/about", "/about", ["Basic Information", "About", "People", "Content", "Review & Publish"],
                      values={"title": title, "slug": saved["slug"]})
    assert saved["summary"] and "qa-matrix publish check" in about, f"{who}: About does not show the summary the API holds; text: {about[:300]}"
    chips = page.wait_with_timeout(20).until(lambda d: page.get_selected_sectors() or False)
    assert sorted(chips) == sorted(s["name"] for s in saved["sectors"]), f"{who}: About sectors {chips} != API {saved['sectors']}"

    contributor, partner = saved["contributors"][0]["fullName"], saved["partnerOrganizations"][0]["name"]
    people = page.open(f"{edit}/people", "/people", ["People & Organisations", contributor, partner])
    assert page.relationship(partner) == "Partner", f"{who}: {partner!r} is not listed as a Partner on People"

    dataset, use_case = saved["datasets"][0]["title"], saved["useCases"][0]["title"]
    page.open(f"{edit}/content", "/content", ["Datasets", "Use Cases", dataset, use_case])

    review = page.open(f"{edit}/publish", "/publish", ["Review & Publish", title, "About", "People", "Content"])
    assert "Needs attention" not in review, f"{who}: Review says Needs attention on a complete draft: {review[:400]}"
    assert "Ready to publish" in review and "1 dataset and 1 use case connected." in review, (
        f"{who}: Review does not report the connected dataset and use case the API holds; shown: {review[-500:]}")
    assert "1 Contributor, 1 Partner" in review, f"{who}: Review does not report the contributor and partner the API holds; shown: {review[-500:]}"
    assert page.is_publish_enabled(), f"{who}: Publish Collaborative is disabled on a complete draft"

    for legacy, step in REDIRECTS.items():
        page.open(f"{edit}/{legacy}", step, ["Review & Publish"])
    landed = page.open(edit, "/publish", ["Review & Publish", title])
    assert landed, f"{who}: the bare edit URL showed nothing"

    bare_id = provider_api.create_draft("collaborative", f"zz-auto-co-bare-{uuid.uuid4().hex[:8]}", org)
    cleanup.track("collaborative", bare_id, org)
    page.open(f"{base}/collaboratives/edit/{bare_id}", "/about", ["Basic Information"])
