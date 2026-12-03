# tests/provider/functional/test_prv_func_217_collaborative_people_organisations.py
#
# Collaborative People step (the same People & Organisations picker as a use
# case's Connect step, 216): a person added there is saved as a contributor, an
# organisation as a partner; its relationship select turns it into a supporter,
# and removing either unlinks it. Each step is read back through the API
# (test_api_091 covers the mutations themselves). The draft is made through the
# API in the account's own org and deleted at teardown.

import uuid

import pytest

from pages.provider.create_collaborative_page import CreateCollaborativePage

pytestmark = pytest.mark.functional

LINKS = """query($id: ID!){ collaborative(pk:$id){ contributors { id }
  partnerOrganizations { id } supportingOrganizations { id } } }"""


def _links(provider_api, co_id):
    body = provider_api.gql(LINKS, {"id": co_id})
    assert not body.get("errors"), f"collaborative({co_id}) failed: {body['errors']}"
    uc = body["data"]["collaborative"]
    ids = lambda rows: sorted(str(r["id"]) for r in rows)
    return ids(uc["contributors"]), ids(uc["partnerOrganizations"]), ids(uc["supportingOrganizations"])


def _wait_links(page, provider_api, co_id, want, what):
    """The API's (contributors, partners, supporters) once they equal `want`, or fail naming them."""
    page.wait_until_synced(confirm=False)
    seen = []
    try:
        page.wait_with_timeout(20).until(lambda d: seen.append(_links(provider_api, co_id)) or seen[-1] == want)
    except Exception:
        pass
    assert seen and seen[-1] == want, (
        f"collaborative {co_id}: after {what} the API holds (contributors, partners, supporters) {seen[-1:]}, expected {want}")


def test_prv_func_217_people_and_organisations_are_linked(driver, base_url, logged_in_provider, provider_api,
                                                          cleanup, writable_org):
    me = provider_api.gql("{ me { id firstName lastName organizationMemberships { organization { id name } } } }")["data"]["me"]
    my_id, my_name = str(me["id"]), f"{me['firstName']} {me['lastName']}".strip()
    org_id = next(str(m["organization"]["id"]) for m in me["organizationMemberships"]
                  if m["organization"]["name"] == writable_org)
    co_id = provider_api.create_draft("collaborative", f"zz-auto-co-{uuid.uuid4().hex[:8]}", writable_org)
    cleanup.track("collaborative", co_id, writable_org)

    driver.get(f"{base_url}/dashboard/organization/{provider_api.org_slug(writable_org)}/collaboratives/edit/{co_id}/people")
    page = CreateCollaborativePage(driver).wait_for_editor()

    page.add_person_or_org(me["firstName"], my_name)
    _wait_links(page, provider_api, co_id, ([my_id], [], []), f"adding {my_name!r} ({my_id})")

    page.add_person_or_org(writable_org, writable_org)
    assert page.relationship(writable_org) == "Partner", f"collaborative {co_id}: org {org_id} ({writable_org!r}) was not added as a Partner"
    _wait_links(page, provider_api, co_id, ([my_id], [org_id], []), f"adding org {writable_org!r} ({org_id})")

    page.set_relationship(writable_org, "Supporter")
    _wait_links(page, provider_api, co_id, ([my_id], [], [org_id]), f"switching org {org_id} to Supporter")

    page.open_step_url("people")
    assert page.is_connected("People & Organisations", my_name), f"collaborative {co_id}: user {my_id} ({my_name!r}) was not listed after a reload"
    assert page.relationship(writable_org) == "Supporter", f"collaborative {co_id}: org {org_id} did not read Supporter after a reload"

    page.remove_connected(writable_org)
    page.remove_connected(my_name)
    _wait_links(page, provider_api, co_id, ([], [], []), "removing both")
