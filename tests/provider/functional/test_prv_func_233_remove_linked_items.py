# tests/provider/functional/test_prv_func_233_remove_linked_items.py
#
# Removing a connected item from a draft's content step: a collaborative's
# Datasets and Use Cases cards (Content step) and a use case's Datasets card
# (Connect step). The links are made through the API, the Remove button is
# pressed in the UI, and the API must then hold the other items only (the removal
# is a save of the whole remaining list, so a second link guards against
# clearing too much). 102 covers connecting and removing through the UI alone.

import uuid

import pytest
import requests

from pages.provider.create_collaborative_page import CreateCollaborativePage
from pages.provider.create_usecase_page import CreateUsecasePage

pytestmark = pytest.mark.functional

READ = {
    "collaborative": "query($id: ID!){ collaborative(pk:$id){ datasets { id title } useCases { id title } } }",
    "usecase": "query($id: ID!){ useCase(pk:$id){ datasets { id title } } }",
}
LINK = {
    ("collaborative", "Datasets"): "mutation($i: String!, $v: [UUID!]!){ updateCollaborativeDatasets(collaborativeId:$i, datasetIds:$v){ __typename } }",
    ("collaborative", "Use Cases"): "mutation($i: String!, $v: [String!]!){ updateCollaborativeUseCases(collaborativeId:$i, useCaseIds:$v){ __typename } }",
    ("usecase", "Datasets"): "mutation($i: String!, $v: [UUID!]!){ updateUsecaseDatasets(useCaseId:$i, datasetIds:$v){ __typename } }",
}
CASES = [
    ("collaborative", "content", "Datasets", "datasets", "dataset"),
    ("collaborative", "content", "Use Cases", "useCases", "usecase"),
    ("usecase", "connect", "Datasets", "datasets", "dataset"),
]
PAGES = {"collaborative": CreateCollaborativePage, "usecase": CreateUsecasePage}
PATH = {"collaborative": "collaboratives/edit/{id}/{step}", "usecase": "usecases/edit/{id}/{step}"}


def _published(api, kind, count):
    base = api.client.endpoint.replace("/api/graphql", "")
    found = requests.get(f"{base}/api/search/{kind}/", params={"size": count}, timeout=30).json()["results"]
    assert len(found) >= count, f"dev has {len(found)} published {kind} records, this test links {count}"
    return [str(r["id"]) for r in found]


def _linked(api, owner_kind, record_id, field):
    body = api.gql(READ[owner_kind], {"id": record_id})
    assert not body.get("errors"), f"{owner_kind}({record_id}) read failed: {body['errors']}"
    record = body["data"]["useCase" if owner_kind == "usecase" else "collaborative"]
    return {str(r["id"]): r["title"] for r in record[field]}


@pytest.mark.parametrize("owner_kind,step,heading,field,item_kind", CASES, ids=lambda v: v if isinstance(v, str) else None)
def test_prv_func_233_remove_a_linked_item(owner_kind, step, heading, field, item_kind, driver, base_url,
                                           logged_in_provider, provider_api, cleanup, writable_org):
    record_id = provider_api.create_draft(owner_kind, f"zz-auto-rm-{uuid.uuid4().hex[:8]}", writable_org)
    cleanup.track(owner_kind, record_id, writable_org)
    keep, drop = _published(provider_api, item_kind, 2)
    body = provider_api.gql(LINK[(owner_kind, heading)], {"i": str(record_id), "v": [keep, drop]}, provider_api.org_slug(writable_org))
    assert not body.get("errors"), f"linking {heading} to {owner_kind} {record_id} failed: {body['errors']}"
    linked = _linked(provider_api, owner_kind, record_id, field)
    assert set(linked) == {keep, drop}, f"{owner_kind} {record_id} holds {linked} after linking {keep} and {drop}"

    slug = provider_api.org_slug(writable_org)
    driver.get(f"{base_url}/dashboard/organization/{slug}/{PATH[owner_kind].format(id=record_id, step=step)}")
    page = PAGES[owner_kind](driver)
    page.wait_for_editor()
    title = linked[drop]
    assert page.is_connected(heading, title, timeout=30), f"{owner_kind} {record_id}: '{title}' is not listed under {heading}"

    page.remove_connected(title)
    seen = []
    try:
        page.wait_with_timeout(20).until(lambda d: seen.append(set(_linked(provider_api, owner_kind, record_id, field))) or seen[-1] == {keep})
    except Exception:
        pass
    assert seen and seen[-1] == {keep}, (
        f"{owner_kind} {record_id}: after removing '{title}' ({drop}) the API holds {seen[-1:]}, expected only {keep}")
