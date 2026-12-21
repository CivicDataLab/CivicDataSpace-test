# tests/provider/functional/test_prv_func_226_admin_and_profile_routes.py
#
# The organization's admin route opened by URL as its admin: the roster it shows
# (name, e-mail, role) equals the API's, and the profile routes open on the
# signed-in user's own details in the individual dashboard and on the
# organization's in the organization dashboard, as the API returns them.
# Read-only: nothing is saved.

import pytest

from pages.provider.members_page import MembersPage
from pages.provider.route_j_page import RouteJPage

pytestmark = pytest.mark.functional

ROSTER = "{ userByOrganization { fullName email organizationMemberships { role { name } } } }"


def test_prv_func_226a_admin_route_lists_the_api_roster(driver, base_url, logged_in_provider, provider_api, writable_org):
    slug = provider_api.org_slug(writable_org)
    body = provider_api.gql(ROSTER, org=slug)
    members = (body.get("data") or {}).get("userByOrganization")
    assert members, f"userByOrganization returned no members for {writable_org!r}: {body.get('errors')}"
    expected = {m["email"]: (m["fullName"], m["organizationMemberships"][0]["role"]["name"].title()) for m in members}

    page = RouteJPage(driver)
    url = f"{base_url}/dashboard/organization/{slug}/admin"
    page.open(url, "/admin", ["Admin & Members", "Manage organisation members and their access.", "Add Member"])
    rows = MembersPage(driver).wait_for_rows(len(expected))
    shown = {r["email"]: r["role"] for r in rows}
    assert shown == {e: role for e, (_, role) in expected.items()}, (
        f"{url}: roster shown (left) differs from the API (right) for {writable_org!r}: {shown} != {expected}")
    text = page.main_text()
    missing = [name for name, _ in expected.values() if " ".join(name.split()) not in text]  # HTML collapses runs of spaces
    assert not missing, f"{url}: member names {missing} are not shown"


def test_prv_func_226b_individual_profile_route_shows_the_users_details(driver, base_url, logged_in_provider, provider_api):
    me = provider_api.profile()
    page = RouteJPage(driver)
    url = f"{page.individual_base(logged_in_provider)}/profile"
    values = {k: me[k] for k in ("firstName", "lastName", "location", "githubProfile", "linkedinProfile", "twitterProfile")}
    page.open(url, "/profile", ["My Profile"], values={**values, "bio": me["bio"]})
    assert "@" not in page.input_value("firstName") + page.input_value("lastName"), f"{url}: a name field holds an e-mail address"


def test_prv_func_226c_organization_profile_route_shows_the_organizations_details(driver, base_url, logged_in_provider,
                                                                              provider_api, writable_org):
    org = provider_api.profile(writable_org)
    url = f"{base_url}/dashboard/organization/{provider_api.org_slug(writable_org)}/profile"
    RouteJPage(driver).open(url, "/profile", ["My Organization Profile", "Organization details"],
                            values={"name": writable_org, "description": org["description"], "location": org["location"],
                                    "homepage": org["homepage"]})
