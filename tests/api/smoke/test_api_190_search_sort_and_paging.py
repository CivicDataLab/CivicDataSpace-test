# tests/api/smoke/test_api_190_search_sort_and_paging.py
#
# The public search API orders and pages what it finds:
#   - sort=alphabetical|recent with order=asc|desc orders the hits by the sorted field;
#   - publisher search sorts by name, or by published dataset count (largest first);
#   - page 2 carries on where page 1 stopped, and a page past the end is empty.
# alphabetical/asc is the default, so only the cases that differ from it are checked.
# Elasticsearch sorts keywords by code point (capitals before lower case) and dates to
# the millisecond, so the check compares raw strings and cuts timestamps to [:23].
# Anonymous GETs only.

import pytest

pytestmark = [pytest.mark.api, pytest.mark.smoke, pytest.mark.regression, pytest.mark.readonly]

SIZE = 100
# entity: (sorted name field, field sort=recent orders by)
FIELDS = {
    "dataset": ("title", "modified"),
    "usecase": ("title", "modified"),
    "aimodel": ("name", "updated_at"),
    "collaborative": ("title", "modified"),
    "publication": ("title", "modified"),
    "event": ("name", "modified"),
}
CASES = [("alphabetical", "desc"), ("recent", "asc"), ("recent", "desc")]


def _search(client, entity, **params):
    resp = client.get(f"/api/search/{entity}/", params=params)
    assert resp.status_code == 200, f"search/{entity}/ {params} answered {resp.status_code}: {resp.text[:200]}"
    return resp.json()


def _assert_ordered(values, desc, what):
    if len(set(values)) < 2:
        pytest.skip(f"{what}: fewer than 2 distinct values to order")
    expected = sorted(values, reverse=desc)
    bad = [i for i, (a, b) in enumerate(zip(values, expected)) if a != b]
    assert not bad, (
        f"{what} is not {'descending' if desc else 'ascending'}: position {bad[0]} has "
        f"{values[bad[0]]!r}, expected {expected[bad[0]]!r}")


@pytest.mark.parametrize("sort,order", CASES, ids=[f"{s}-{o}" for s, o in CASES])
@pytest.mark.parametrize("entity", FIELDS)
def test_api_190a_search_orders_by_the_requested_field(anon_api_client, entity, sort, order):
    name, modified = FIELDS[entity]
    hits = _search(anon_api_client, entity, sort=sort, order=order, size=SIZE)["results"]
    values = [h[name] for h in hits] if sort == "alphabetical" else [h[modified][:23] for h in hits]
    _assert_ordered(values, order == "desc", f"search/{entity}/ sort={sort} order={order} ({name if sort == 'alphabetical' else modified})")


@pytest.mark.parametrize("entity,sort,order,field", [
    ("dataset", "popular", "desc", "download_count"),
    ("aimodel", "created", "asc", "created_at"),
    ("publication", "created", "asc", "created"),
], ids=["dataset-popular", "aimodel-created", "publication-created"])
def test_api_190e_entity_specific_sort_orders_by_its_field(anon_api_client, entity, sort, order, field):
    """Unsorted results already come newest first for some entities, so `created` is checked ascending."""
    hits = _search(anon_api_client, entity, sort=sort, order=order, size=SIZE)["results"]
    values = [h[field][:23] if isinstance(h[field], str) else h[field] for h in hits]
    _assert_ordered(values, order == "desc", f"search/{entity}/ sort={sort} order={order} ({field})")


@pytest.mark.parametrize("sort,field,desc", [
    ("alphabetical", "name", False),
    ("datasets_count", "published_datasets_count", True),
], ids=["alphabetical", "datasets_count"])
def test_api_190b_publisher_search_orders_by_the_requested_field(anon_api_client, sort, field, desc):
    hits = _search(anon_api_client, "publisher", sort=sort, size=SIZE)["results"]
    _assert_ordered([h[field] for h in hits], desc, f"search/publisher/ sort={sort} ({field})")


@pytest.mark.parametrize("entity", [*FIELDS, "publisher"])
def test_api_190c_page_two_follows_page_one(anon_api_client, entity):
    """Oldest first, so a record published mid-test lands at the end, not between the pages.
    Publisher search has no oldest-first order (recent is newest first), so it goes by name."""
    order = {"sort": "alphabetical"} if entity == "publisher" else {"sort": "recent", "order": "asc"}
    whole = _search(anon_api_client, entity, page=1, size=10, **order)
    if whole["total"] < 6:
        pytest.skip(f"search/{entity}/ has {whole['total']} records, page 2 of 5 would be empty")
    ids = lambda body: [(h.get("publisher_type"), str(h["id"])) for h in body["results"]]
    first, second = (_search(anon_api_client, entity, page=p, size=5, **order) for p in (1, 2))
    assert not set(ids(first)) & set(ids(second)), f"search/{entity}/ pages 1 and 2 share {set(ids(first)) & set(ids(second))}"
    assert ids(first) + ids(second) == ids(whole), (
        f"search/{entity}/ pages 1+2 of 5 are {ids(first) + ids(second)}, page 1 of 10 is {ids(whole)}")


@pytest.mark.parametrize("entity", [*FIELDS, "publisher"])
def test_api_190d_page_past_the_end_is_empty(anon_api_client, entity):
    """Page 2000 of 5 is result 10000, the last one the API pages to; no entity has that many."""
    past = _search(anon_api_client, entity, page=2000, size=5)
    assert past["results"] == [], f"search/{entity}/ page 2000 of 5 (total {past['total']}) lists {len(past['results'])} hits"
