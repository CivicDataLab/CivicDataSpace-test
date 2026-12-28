# tests/provider/functional/test_prv_func_313_org_rename_to_taken_name.py
#
# Renaming an organisation on its profile page to the name of another organisation is refused
# by the API (api_084). The page must say so, not show "Organization updated successfully",
# and the organisation keeps its name. Runs as the admin of `writable_org`; nothing is saved.

import pytest

pytestmark = pytest.mark.functional

ORGS = "{ organizations { id name } }"
RENAME = "mutation($i: OrganizationInputPartial!){ updateOrganization(input: $i){ __typename } }"


def test_prv_func_313_taken_name_is_refused_on_the_profile_page(open_profile, provider_api, writable_org):
    orgs = provider_api.gql(ORGS)["data"]["organizations"]
    taken = next((o["name"] for o in orgs if o["name"] != writable_org), None)
    if not taken:
        pytest.skip("the account belongs to no other organisation whose name could be taken")
    page = open_profile("org")
    assert page.field_value("name") == writable_org, f"the profile page is not {writable_org!r}'s"
    own_id = next(o["id"] for o in orgs if o["name"] == writable_org)
    page.enter_field("name", taken)
    try:
        toast = page.press_save()
    finally:
        names = {o["id"]: o["name"] for o in provider_api.gql(ORGS)["data"]["organizations"]}
        if names.get(own_id) != writable_org:
            provider_api.gql(RENAME, {"i": {"id": own_id, "name": writable_org}})
    assert names.get(own_id) == writable_org, f"{writable_org!r} was renamed to {taken!r} (organisations now {names})"
    assert toast == "error", f"renaming {writable_org!r} to the taken name {taken!r} showed a success toast, not the refusal"
