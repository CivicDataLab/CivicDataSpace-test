# tests/provider/functional/test_prv_func_290_collaborative_create_new_use_case.py
#
# Collaborative Content step, Use Cases card: "+ Create New Use Case" makes a draft
# use case in the same organization, links it to the collaborative, and opens its
# Builder. The API is the judge of the link and of where the use case was made.
# The collaborative is made through the API in the account's own org; both are
# deleted at teardown.

import uuid

import pytest

from pages.provider.create_collaborative_page import CreateCollaborativePage
from tests.api.collaborative_links import orgs

pytestmark = pytest.mark.functional

READ = """query($c: ID!, $u: ID!){ collaborative(pk:$c){ useCases { id } }
  useCase(pk:$u){ status organization { id } } }"""


def test_prv_func_290_create_new_use_case_links_it(driver, base_url, logged_in_provider, provider_api, cleanup,
                                                   writable_org):
    cid = provider_api.create_draft("collaborative", f"zz-auto-newuc-{uuid.uuid4().hex[:8]}", writable_org)
    cleanup.track("collaborative", cid, writable_org)
    driver.get(f"{base_url}/dashboard/organization/{provider_api.org_slug(writable_org)}/collaboratives/edit/{cid}/content")
    page = CreateCollaborativePage(driver)
    page.wait_for_editor()

    uc_id = page.create_new_usecase()
    cleanup.track("usecase", uc_id, writable_org)

    body = provider_api.gql(READ, {"c": cid, "u": uc_id})
    assert not body.get("errors"), f"reading collaborative {cid} / use case {uc_id} failed: {body['errors']}"
    linked = [str(u["id"]) for u in body["data"]["collaborative"]["useCases"]]
    use_case = body["data"]["useCase"]
    assert linked == [uc_id], f"collaborative {cid} links {linked} after creating use case {uc_id} from its Content step"
    assert use_case["status"] == "DRAFT" and str((use_case["organization"] or {}).get("id")) == str(
        orgs(provider_api)[writable_org]), f"use case {uc_id} was not made as a draft of {writable_org}: {use_case}"
