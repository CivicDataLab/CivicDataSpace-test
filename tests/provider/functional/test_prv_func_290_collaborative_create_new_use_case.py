# tests/provider/functional/test_prv_func_290_collaborative_create_new_use_case.py
#
# Making a use case from a collaborative's Content step. The Resources card
# (DataSpaceFrontend#604) has a full Create Use Case form: it publishes the use case,
# links it, and stays on the step. The Use Cases card it replaces made an empty draft,
# linked it, and opened its Builder. On both, the use case belongs to the
# collaborative's organization. The API is the judge of the link and of what was made.
# The collaborative is made through the API in the account's own org; both are
# deleted at teardown.

import uuid

import pytest

from pages.provider.create_collaborative_page import CreateCollaborativePage
from tests.api import collaborative_links as links
from tests.data.test_data import CollaborativeTestData

pytestmark = pytest.mark.functional

READ = """query($c: ID!){ collaborative(pk:$c){ useCases { id title status summary logo { name } organization { id }
  sectors { name } sdgs { name } datasets { title } } } }"""


def linked(api, collaborative_id):
    body = api.gql(READ, {"c": collaborative_id})
    assert not body.get("errors"), f"reading collaborative {collaborative_id} failed: {body['errors']}"
    return body["data"]["collaborative"]["useCases"]


def test_prv_func_290_create_new_use_case_links_it(driver, base_url, logged_in_provider, provider_api, cleanup,
                                                   writable_org, sector_name, sample_logo_path):
    cid = provider_api.create_draft("collaborative", f"zz-auto-newuc-{uuid.uuid4().hex[:8]}", writable_org)
    cleanup.track("collaborative", cid, writable_org)
    driver.get(f"{base_url}/dashboard/organization/{provider_api.org_slug(writable_org)}/collaboratives/edit/{cid}/content")
    page = CreateCollaborativePage(driver)
    page.wait_for_editor()
    org_id = str(links.orgs(provider_api)[writable_org])

    if not page.has_resources_card():
        uc_id = page.create_new_usecase()
        cleanup.track("usecase", uc_id, writable_org)
        made = linked(provider_api, cid)
        assert [str(u["id"]) for u in made] == [uc_id], (
            f"collaborative {cid} links {made} after creating use case {uc_id} from its Content step")
        assert made[0]["status"] == "DRAFT" and str((made[0]["organization"] or {}).get("id")) == org_id, (
            f"use case {uc_id} was not made as a draft of {writable_org}: {made[0]}")
        return

    title = f"zz-auto-newuc-{uuid.uuid4().hex[:8]}"
    [(_, dataset)] = provider_api.published("dataset")
    page.choose_resource("Create Use Case").fill_new_usecase(
        title, "zz-auto use case made from the Resources card", sector_name, CollaborativeTestData.SDG_GOALS, dataset,
        sample_logo_path).submit_drawer("Create & Add Use Case")
    try:
        page.wait_for_no_drawer(90)
        assert page.is_connected("Use Cases", title), f"{title!r} is not listed under Use Cases after it was made"
        assert driver.current_url.split("?")[0].endswith(f"/collaboratives/edit/{cid}/content"), (
            f"making a use case left the Content step for {driver.current_url}")
    finally:
        made = linked(provider_api, cid)
        for use_case in made:
            links.switch(provider_api, "usecase", use_case["id"], publish=False)  # DataSpaceBackend#396
            cleanup.track("usecase", use_case["id"], writable_org)
    assert len(made) == 1, f"collaborative {cid} links {made} after making one use case"
    [uc] = made
    got = {"title": uc["title"], "status": uc["status"], "organization": str((uc["organization"] or {}).get("id")),
           "sectors": [s["name"] for s in uc["sectors"]], "sdgs": [s["name"] for s in uc["sdgs"]],
           "datasets": [d["title"].strip() for d in uc["datasets"]], "thumbnail": bool(uc["logo"]),
           # the rich text editor stores spaces as &nbsp;
           "content": "zz-auto use case made from the Resources card" in (uc["summary"] or "").replace("&nbsp;", " ")}
    want = {"title": title, "status": "PUBLISHED", "organization": org_id, "sectors": [sector_name],
            "sdgs": [CollaborativeTestData.SDG_GOALS.split(". ", 1)[1]], "datasets": [dataset.strip()], "thumbnail": True,
            "content": True}
    assert got == want, f"use case {uc['id']} made from the Resources card holds {got}, expected {want}"
