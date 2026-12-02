# tests/provider/functional/test_prv_func_216_usecase_people_organisations.py
#
# Use case Connect step, People & Organisations: a person added there is saved
# as a contributor, an organisation as a partner; its relationship select turns
# it into a supporter, and removing either unlinks it. Each step is read back
# through the API (test_api_089 covers the mutations themselves). The draft is
# made through the API in the account's own org and deleted at teardown.

import uuid

import pytest

from pages.provider.create_usecase_page import CreateUsecasePage

pytestmark = pytest.mark.functional

LINKS = """query($id: ID!){ useCase(pk:$id){ contributors { id }
  partnerOrganizations { id } supportingOrganizations { id } } }"""


def _links(provider_api, uc_id):
    body = provider_api.gql(LINKS, {"id": uc_id})
    assert not body.get("errors"), f"useCase({uc_id}) failed: {body['errors']}"
    uc = body["data"]["useCase"]
    ids = lambda rows: sorted(str(r["id"]) for r in rows)
    return ids(uc["contributors"]), ids(uc["partnerOrganizations"]), ids(uc["supportingOrganizations"])


def _wait_links(page, provider_api, uc_id, want, what):
    """The API's (contributors, partners, supporters) once they equal `want`, or fail naming them."""
    page.wait_until_synced(confirm=False)
    seen = []
    try:
        page.wait_with_timeout(20).until(lambda d: seen.append(_links(provider_api, uc_id)) or seen[-1] == want)
    except Exception:
        pass
    assert seen and seen[-1] == want, (
        f"use case {uc_id}: after {what} the API holds (contributors, partners, supporters) {seen[-1:]}, expected {want}")


def test_prv_func_216_people_and_organisations_are_linked(driver, base_url, logged_in_provider, provider_api,
                                                          cleanup, writable_org):
    me = provider_api.gql("{ me { id firstName lastName organizationMemberships { organization { id name } } } }")["data"]["me"]
    my_id, my_name = str(me["id"]), f"{me['firstName']} {me['lastName']}".strip()
    org_id = next(str(m["organization"]["id"]) for m in me["organizationMemberships"]
                  if m["organization"]["name"] == writable_org)
    uc_id = provider_api.create_draft("usecase", f"zz-auto-uc-{uuid.uuid4().hex[:8]}", writable_org)
    cleanup.track("usecase", uc_id, writable_org)

    driver.get(f"{base_url}/dashboard/organization/{provider_api.org_slug(writable_org)}/usecases/edit/{uc_id}/connect")
    page = CreateUsecasePage(driver).wait_for_editor()

    page.add_person_or_org(me["firstName"], my_name)
    _wait_links(page, provider_api, uc_id, ([my_id], [], []), f"adding {my_name!r} ({my_id})")

    page.add_person_or_org(writable_org, writable_org)
    assert page.relationship(writable_org) == "Partner", f"use case {uc_id}: org {org_id} ({writable_org!r}) was not added as a Partner"
    _wait_links(page, provider_api, uc_id, ([my_id], [org_id], []), f"adding org {writable_org!r} ({org_id})")

    page.set_relationship(writable_org, "Supporter")
    _wait_links(page, provider_api, uc_id, ([my_id], [], [org_id]), f"switching org {org_id} to Supporter")

    page.open_step_url("connect")
    assert page.is_connected("People & Organisations", my_name), f"use case {uc_id}: user {my_id} ({my_name!r}) was not listed after a reload"
    assert page.relationship(writable_org) == "Supporter", f"use case {uc_id}: org {org_id} did not read Supporter after a reload"

    page.remove_connected(writable_org)
    page.remove_connected(my_name)
    _wait_links(page, provider_api, uc_id, ([], [], []), "removing both")
