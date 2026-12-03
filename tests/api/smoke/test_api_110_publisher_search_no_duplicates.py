# tests/api/smoke/test_api_110_publisher_search_no_duplicates.py
#
# /api/search/publisher/ lists each publisher once, and `total` counts distinct
# publishers (DataSpaceBackend#352). Read-only.

import pytest

pytestmark = [pytest.mark.api, pytest.mark.smoke, pytest.mark.readonly]


def check(body):
    results = body["results"]
    keys = [(r["id"], r.get("type") or r.get("publisher_type")) for r in results]
    repeated = sorted({k for k in keys if keys.count(k) > 1})
    assert not repeated, f"{len(repeated)} publishers are listed more than once (id, type): {repeated}"
    assert body["total"] == len(set(keys)), (
        f"total is {body['total']} but there are {len(set(keys))} distinct publishers")


def test_api_110a_publisher_search_lists_each_publisher_once(anon_api_client):
    resp = anon_api_client.get("/api/search/publisher/?size=500")
    assert resp.status_code == 200, f"publisher search answered {resp.status_code}"
    check(resp.json())
