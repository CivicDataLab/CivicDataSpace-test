# tests/api/smoke/test_api_181_org_profile_update_by_role.py
#
# The organisation profile (dashboard/.../profile) is saved with updateOrganization. A viewer
# of the organisation and an account with no role in it, both sending the organisation's
# header, must be refused and change nothing. Accounts and roles as in api_056. If a call
# gets through, the admin writes the original location back.

import pytest

from tests.api.smoke.test_api_056_org_role_matrix import ROLES, accounts  # noqa: F401 (fixture)

pytestmark = [pytest.mark.api, pytest.mark.smoke]

UPDATE = "mutation($i: OrganizationInputPartial!){ updateOrganization(input: $i){ __typename } }"
PROBE = "zz-auto-role-probe-location"


@pytest.mark.parametrize("role", ["viewer", "outsider"])
def test_api_181_org_profile_update_is_refused_without_change_rights(accounts, role):
    slot, org, admin_slot = ROLES[role]
    caller, admin = accounts[slot], accounts[admin_slot]
    before = admin.profile(org)
    assert before["location"] != PROBE, f"{org} already holds the probe location"
    try:
        body = caller.gql(UPDATE, {"i": {"id": before["id"], "location": PROBE}}, caller._owner(org))
        after = admin.profile(org)
        assert after["location"] == before["location"], (
            f"account {slot} ({role} of {org}) changed the organisation's location: {before['location']!r} -> "
            f"{after['location']!r}; response {body}")
        assert body.get("errors") and not (body.get("data") or {}).get("updateOrganization"), (
            f"account {slot} ({role} of {org}) was not refused: {body}")
    finally:
        if admin.profile(org)["location"] == PROBE:
            admin.restore_profile({"id": before["id"], "location": before["location"]}, org)
