# tests/api/smoke/test_api_192_search_param_handling.py
#
# Search must cope with parameters a client gets wrong or repeats:
#   - an unknown `order` gives a 4xx or is ignored, never a 500. Today every search view
#     but publisher hands it straight to Elasticsearch and answers 500 (dev and prod,
#     2026-12-28; no card yet, listed in known_failures.txt);
#   - a filter sent twice (?sectors=A&sectors=B) means A or B, the same as ?sectors=A,B.
#     The view ORs every value, but its cache key reads only the last one, so the
#     repeated form can be served the cached result for ?sectors=B alone (seen on dev for
#     2 of 3 page sizes, 2026-12-28; no card yet, listed in known_failures.txt).
#   - bad paging (page 0, a size that is not a number, past result 10000) is a 400 that
#     says why, on every search route.
# 192a/b are not readonly: both fail on prod too. Anonymous GETs only.

import pytest

pytestmark = [pytest.mark.api, pytest.mark.smoke, pytest.mark.regression]

ENTITIES = ["dataset", "usecase", "aimodel", "collaborative", "publication", "event"]


def _total(client, params):
    resp = client.get("/api/search/dataset/", params=params)
    assert resp.status_code == 200, f"search/dataset/ {params} answered {resp.status_code}: {resp.text[:200]}"
    return resp.json()["total"]


@pytest.mark.parametrize("entity", ENTITIES)
def test_api_192a_unknown_sort_order_is_not_a_server_error(anon_api_client, entity):
    resp = anon_api_client.get(f"/api/search/{entity}/", params={"sort": "alphabetical", "order": "sideways"})
    assert resp.status_code < 500, f"search/{entity}/?order=sideways answered {resp.status_code}: {resp.text[:200]}"


def test_api_192b_repeated_filter_means_either_value(anon_api_client):
    resp = anon_api_client.get("/api/search/dataset/", params={"size": 1})
    sectors = sorted(resp.json()["aggregations"]["sectors"].items(), key=lambda kv: kv[1])
    if len(sectors) < 2:
        pytest.skip("fewer than 2 sectors on this backend")
    (a, _), (b, _) = sectors[-2:]
    # Odd page sizes, one per try: the cache key hash differs per backend worker, so one
    # try can miss the collision.
    for size in (41, 43, 47, 53, 59):
        only_b = _total(anon_api_client, [("sectors", b), ("size", size)])
        either = _total(anon_api_client, [("sectors", f"{a},{b}"), ("size", size)])
        if either == only_b:
            pytest.skip(f"every dataset in {a!r} is also in {b!r}, so the forms cannot differ")
        repeated = _total(anon_api_client, [("sectors", a), ("sectors", b), ("size", size)])
        assert repeated == either, (
            f"search/dataset/?sectors={a}&sectors={b}&size={size} found {repeated}, ?sectors={a},{b} {either} "
            f"(?sectors={b} alone {only_b})")


@pytest.mark.readonly
@pytest.mark.parametrize("params", [{"page": 0}, {"size": "abc"}, {"page": 1, "size": 10001}], ids=["page-0", "size-abc", "past-10000"])
@pytest.mark.parametrize("path", [*(f"/api/search/{e}/" for e in [*ENTITIES, "publisher", "unified"]), "/api/trending/datasets/"])
def test_api_192c_bad_paging_is_a_400_that_says_why(anon_api_client, path, params):
    """test_api_047 only rules out a 500 on four of these; every search route shares one paging check."""
    resp = anon_api_client.get(path, params=params)
    assert resp.status_code == 400, f"{path} {params} answered {resp.status_code}: {resp.text[:200]}"
    assert resp.json().get("error"), f"{path} {params} gave no reason: {resp.text[:200]}"
