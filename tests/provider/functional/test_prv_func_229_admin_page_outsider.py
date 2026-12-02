# tests/provider/functional/test_prv_func_229_admin_page_outsider.py
#
# The organization's Admin & Members page must be refused to an account with a Viewer
# role and to one with no role: no Add Member button, no member roster. The org's admin
# opens it first and must get both. Nothing on the page is clicked.
# Known failure: DataSpaceFrontend#574.

import os

import pytest

from pages.provider.members_page import MembersPage
from pages.provider.route_i_page import RouteIPage
from utils.provider_api import ProviderAPI

pytestmark = pytest.mark.functional

VIEWER, OUTSIDER = 5, 2
ROLE = "{ me { organizationMemberships { organization { name } role { name } } } }"


def _role_in(n, org):
    body = ProviderAPI(os.environ[f"TEST_EMAIL_{n}"], os.environ[f"TEST_PASSWORD_{n}"]).gql(ROLE)
    return {m["organization"]["name"]: m["role"]["name"] for m in body["data"]["me"]["organizationMemberships"]}.get(org)


@pytest.mark.parametrize("account,role", [(VIEWER, "viewer"), (OUTSIDER, None)])
def test_prv_func_229a_admin_page_is_refused_to_an_account_without_admin_rights(
    driver, base_url, logged_in_provider, provider_api, writable_org, account, role
):
    assert _role_in(account, writable_org) == role, f"account {account} does not hold role {role!r} in {writable_org}"
    url = f"{base_url}/dashboard/organization/{provider_api.org_slug(writable_org)}/admin"
    page = RouteIPage(driver)
    members = MembersPage(driver)

    text = page.open(url, expect=["Add Member"])
    roster = page.wait_with_timeout(30).until(lambda d: members.rows())
    assert "Add Member" in text and roster, f"{url}: the org's own admin was not given Add Member and the roster"

    page.sign_in_as(base_url, account)
    text = page.open(url, expect=["Add Member"], timeout=20)
    rows = members.rows()
    assert "Add Member" not in text and not rows, (
        f"account {account} (role {role!r} in {writable_org}) was given the admin page at {url}: "
        f"Add Member shown={'Add Member' in text}, {len(rows)} roster rows")
