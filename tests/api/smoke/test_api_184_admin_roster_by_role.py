# tests/api/smoke/test_api_184_admin_roster_by_role.py
#
# The Admin & Members page reads its roster with userByOrganization, keyed by the organisation
# header. A viewer of the organisation gets the same roster as its admin; an account with no
# role in it, and an anonymous caller, get nobody. Accounts and roles as in api_056. Read-only.

import pytest

from tests.api import publications as pub
from tests.api.aimodel_files import anonymous
from tests.api.smoke.test_api_056_org_role_matrix import ROLES, accounts  # noqa: F401 (fixture)

pytestmark = [pytest.mark.api, pytest.mark.smoke]

ROSTER = "{ userByOrganization { id email } }"


def _roster(body):
    assert "errors" not in body, f"userByOrganization: GraphQL errors {body['errors']}"
    return sorted(u["id"] for u in body["data"]["userByOrganization"])


@pytest.mark.parametrize("caller", ["viewer", "outsider", "anonymous"])
def test_api_184_roster_is_for_members_only(accounts, caller):
    slot, org, admin_slot = ROLES["outsider" if caller == "anonymous" else caller]
    admin = accounts[admin_slot]
    slug = admin.org_slug(org)
    expected = _roster(admin.gql(ROSTER, org=slug))
    assert expected, f"the admin of {org} reads an empty roster, so the check below proves nothing"
    if caller == "anonymous":
        got = _roster(pub.gql(anonymous(), ROSTER, org=slug))
    else:
        got = _roster(accounts[slot].gql(ROSTER, org=slug))
    want = expected if caller == "viewer" else []
    assert got == want, f"{caller} (account {slot if caller != 'anonymous' else '-'}) of {org} read roster {got}, expected {want}"
