# tests/api/smoke/test_api_191_search_facets_and_unified_types.py
#
# Search facets narrow the hits, and the counts the API returns agree with the hits:
#   - filtering by a facet value returns only hits carrying it, and the same response
#     counts all of them under that value;
#   - a geography filter also finds records tagged with a place inside it;
#   - unified search with types=X counts only X, and the per-type counts add up to its total.
# Each check reads a single response, so the hour-long search cache and other runs
# publishing records cannot make two requests disagree. Anonymous GETs only; all but
# 191e (a known failure on prod too) are readonly.

import pytest

pytestmark = [pytest.mark.api, pytest.mark.smoke, pytest.mark.regression]

SIZE = 1000
FACETS = [
    ("dataset", "sectors"), ("dataset", "tags"), ("dataset", "formats"), ("dataset", "dataset_type"),
    ("usecase", "sectors"), ("usecase", "tags"),
    ("collaborative", "sectors"), ("collaborative", "tags"),
    ("aimodel", "sectors"), ("aimodel", "tags"), ("aimodel", "domain"), ("aimodel", "lifecycle_stage"),
    ("publication", "sectors"), ("publication", "resource_type"),
    ("publisher", "publisher_type"), ("publisher", "organization_types"),
]
TYPES = ["dataset", "usecase", "aimodel", "publication", "collaborative", "event", "publisher"]


def _search(client, entity, **params):
    resp = client.get(f"/api/search/{entity}/", params=params)
    assert resp.status_code == 200, f"search/{entity}/ {params} answered {resp.status_code}: {resp.text[:200]}"
    return resp.json()


def _counts(agg):
    """{value: count} from either the API's flattened facets or a raw Elasticsearch terms bucket list."""
    if "buckets" in agg:
        return {b["key"]: b["doc_count"] for b in agg["buckets"]}
    return agg


def _values(hit, facet):
    value = hit.get(facet)
    return value if isinstance(value, list) else [value]


def _narrowing_value(client, entity, facet):
    """The commonest value that some but not all records carry: a rare one may be a test record
    deleted since the facet was cached. Commas split filter values, so none of those."""
    body = _search(client, entity, size=1)
    counts = {v: c for v, c in _counts(body["aggregations"].get(facet, {})).items()
              if 0 < c < body["total"] and "," not in str(v)}
    if not counts:
        pytest.skip(f"search/{entity}/ has no {facet} value that only some records carry")
    return max(counts, key=counts.get)


@pytest.mark.readonly
@pytest.mark.parametrize("entity,facet", FACETS, ids=[f"{e}-{f}" for e, f in FACETS])
def test_api_191a_facet_filter_returns_only_matching_hits(anon_api_client, entity, facet):
    value = _narrowing_value(anon_api_client, entity, facet)
    body = _search(anon_api_client, entity, size=SIZE, **{facet: value})
    where = f"search/{entity}/?{facet}={value}"
    assert body["total"] > 0, f"{where} found nothing"
    stray = [h.get("title") or h.get("name") for h in body["results"] if value not in _values(h, facet)]
    assert not stray, f"{where} lists records without {value!r}: {stray[:5]}"
    assert len(body["results"]) == body["total"], f"{where} lists {len(body['results'])} of its {body['total']} records"
    counted = _counts(body["aggregations"][facet]).get(value)
    assert counted == body["total"], f"{where} counts {counted} under {value!r} but found {body['total']}"


@pytest.mark.readonly
def test_api_191b_geography_filter_includes_places_inside_it(anon_api_client):
    """Datasets tagged only with a state (Assam, Odisha...) are found by filtering on India."""
    geos = _counts(_search(anon_api_client, "dataset", size=1)["aggregations"]["geographies"])
    if "India" not in geos:
        pytest.skip("no dataset tagged India on this backend")
    found = _search(anon_api_client, "dataset", size=1000, geographies="India")
    inside = [h["geographies"] for h in found["results"] if "India" not in h["geographies"]]
    assert inside, (
        f"search/dataset/?geographies=India found {found['total']} datasets, all tagged India itself "
        f"({geos['India']} are): none tagged only with a place inside India")


@pytest.mark.readonly
@pytest.mark.parametrize("types", [*TYPES, "usecase,aimodel"])
def test_api_191c_unified_search_counts_only_the_requested_types(anon_api_client, types):
    body = _search(anon_api_client, "unified", types=types, size=50)
    wanted = set(types.split(","))
    counted = body["aggregations"].get("types", {})
    assert body["total"] > 0, f"search/unified/?types={types} found nothing"
    assert set(counted) <= wanted, f"search/unified/?types={types} counts other types: {counted}"
    assert sum(counted.values()) == body["total"], f"search/unified/?types={types} counts {counted}, total {body['total']}"
    stray = {h.get("type") for h in body["results"]} - wanted
    assert not stray, f"search/unified/?types={types} returns {stray} hits"


@pytest.mark.readonly
def test_api_191d_unified_search_counts_add_up_to_its_total(anon_api_client):
    body = _search(anon_api_client, "unified", size=1)
    counted = body["aggregations"]["types"]
    assert counted and set(counted) <= set(TYPES), f"search/unified/ counts types {sorted(counted)}, expected some of {TYPES}"
    assert sum(counted.values()) == body["total"], f"search/unified/ counts {counted}, total {body['total']}"


def test_api_191e_publisher_search_lists_the_sectors_it_counts(anon_api_client):
    """Each publisher carries the sectors behind its contributed_sectors_count, so the sectors
    facet and ?sectors= work. Today `sectors` is always null and the facet empty (dev and prod,
    2026-12-28; no card yet, listed in known_failures.txt)."""
    body = _search(anon_api_client, "publisher", size=SIZE)
    counted = [h for h in body["results"] if h.get("contributed_sectors_count")]
    if not counted:
        pytest.skip("no publisher has contributed to a sector")
    wrong = [(h["name"], h["contributed_sectors_count"], h.get("sectors")) for h in counted
             if len(h.get("sectors") or []) != h["contributed_sectors_count"]]
    assert not wrong, f"search/publisher/ hits whose sectors do not match contributed_sectors_count: {wrong[:5]}"
    assert body["aggregations"]["sectors"], "search/publisher/ has an empty sectors facet"
