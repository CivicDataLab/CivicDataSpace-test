# tests/provider/smoke/test_prv_030_org_dashboard_access.py
#
# DataSpaceFrontend#586: an organization's dashboard is for its members.
# - A signed-in user who is not a member gets "Page not found" at
#   /dashboard/organization/<slug>/..., where before the dashboard rendered for
#   any slug typed in the address bar.
# - On "Admin & Members", only an admin of the organization gets "Add Member"
#   and the edit / remove row actions; an editor or viewer sees the list only.
#
# Read-only. Organizations and roles are read live: the outsider org is a
# public publisher the account has no membership in, the non-admin org one
# where the account's role is not admin.

import pytest

from locators.provider.route_i_locators import RouteILocators as R
from pages.provider.members_page import MembersPage
from pages.provider.route_i_page import RouteIPage

pytestmark = [pytest.mark.smoke, pytest.mark.regression]

ME = "{ organizations { slug } me { organizationMemberships { role { name } organization { name slug } } } }"
PUBLISHERS = "{ getPublishers { __typename ... on TypeOrganization { slug } } }"
MEMBERS = "{ userByOrganization { email } }"


@pytest.fixture
def memberships(provider_api):
    body = provider_api.gql(ME)
    assert not body.get("errors"), f"reading the account's organizations failed: {body['errors']}"
    rows = body["data"]["me"]["organizationMemberships"]
    if len(body["data"]["organizations"]) > len(rows):
        pytest.skip("this account sees organizations it is no member of (superuser), so no dashboard is closed to it")
    return {m["organization"]["slug"]: (m["organization"]["name"], m["role"]["name"].lower()) for m in rows}


@pytest.fixture
def outsider_org(provider_api, memberships):
    body = provider_api.gql(PUBLISHERS)
    assert not body.get("errors"), f"getPublishers failed: {body['errors']}"
    slugs = [p["slug"] for p in body["data"]["getPublishers"] if p["__typename"] == "TypeOrganization"]
    slug = next((s for s in slugs if s not in memberships), None)
    if not slug:
        pytest.skip("the account is a member of every publishing organization")
    return slug


def test_prv_030a_non_member_gets_not_found_on_an_org_dashboard(
    driver, base_url, logged_in_provider, memberships, outsider_org
):
    """
    Steps:
      1. As a signed-in user, open /dashboard/organization/<org they are not in>/dataset
      2. Check the 404 page shows and the organization's dashboard does not
    """
    url = f"{base_url}/dashboard/organization/{outsider_org}/dataset"
    text = RouteIPage(driver).open(url, expect=("Page not found",))
    assert "Page not found" in text, f"{url} (account is not a member) did not answer 'Page not found'; it shows: {text[:300]!r}"
    assert not MembersPage(driver).has_sidebar_link(), f"{url} still renders the organization's dashboard sidebar"


def test_prv_030b_member_still_gets_the_org_dashboard(driver, base_url, logged_in_provider, memberships):
    """The member's own organization still opens: the gate must not close it to everyone."""
    if not memberships:
        pytest.skip("this account is a member of no organization")
    slug = sorted(memberships)[0]
    url = f"{base_url}/dashboard/organization/{slug}/dataset"
    RouteIPage(driver).open(url)
    assert MembersPage(driver).has_sidebar_link(timeout=30), (
        f"{url} (account is {memberships[slug][1]} of it) did not render the dashboard: "
        f"{[e for e in R.ERROR_TEXT if e in RouteIPage(driver).text()]}")


def test_prv_030c_non_admin_gets_no_member_management(driver, logged_in_provider, provider_api, memberships):
    """
    Steps:
      1. Open "Admin & Members" of an organization where the account is editor or viewer
      2. Check the members are listed with no "Add Member" and no row actions
    """
    org = next(((name, role) for name, role in memberships.values() if role != "admin"), None)
    if not org:
        pytest.skip("this account is admin of every organization it belongs to")
    name, role = org
    slug = next(s for s, (n, _) in memberships.items() if n == name)
    members = (provider_api.gql(MEMBERS, org=slug).get("data") or {}).get("userByOrganization") or []
    assert members, f"userByOrganization listed nobody for {name!r}"

    logged_in_provider.goto_organizations().select_org(name)
    page = MembersPage(driver).open()
    rows = page.wait_for_rows(len(members), with_actions=False)
    assert not page.has_add_button(), f"{role} of {name!r} is offered 'Add Member'"
    with_actions = [r for r in rows if r["actions"]]
    assert not with_actions, f"{role} of {name!r} is offered member actions: {with_actions}"
