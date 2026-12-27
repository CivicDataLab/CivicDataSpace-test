# tests/api/smoke/test_api_195_trending_datasets.py
#
# GET /api/trending/datasets/ is documented as "datasets with a trending score, highest
# first, `limit` of them (10 by default)". Checked on dev 2026-12-28, two parts fail
# (no card yet, both in known_failures.txt):
#   - the parent search view re-sorts by its default (alphabetical), replacing the
#     trending sort, so the list comes back by title;
#   - `limit` is not a known parameter, so it is read as a metadata filter and any
#     value returns no datasets.
# Anonymous GETs only.

import pytest

pytestmark = [pytest.mark.api, pytest.mark.smoke, pytest.mark.regression]


def _trending(client, **params):
    resp = client.get("/api/trending/datasets/", params=params)
    assert resp.status_code == 200, f"trending/datasets/ {params} answered {resp.status_code}: {resp.text[:200]}"
    return resp.json()


@pytest.mark.readonly
def test_api_195a_lists_only_trending_datasets(anon_api_client):
    hits = _trending(anon_api_client)["results"]
    if not hits:
        pytest.skip("no trending datasets on this backend")
    cold = [(h["title"], h["trending_score"]) for h in hits if not h["trending_score"] > 0]
    assert not cold, f"trending/datasets/ lists datasets with no trending score: {cold}"


def test_api_195b_highest_trending_score_first(anon_api_client):
    scores = [h["trending_score"] for h in _trending(anon_api_client)["results"]]
    if len(set(scores)) < 2:
        pytest.skip("fewer than 2 distinct trending scores")
    assert scores == sorted(scores, reverse=True), f"trending/datasets/ is not highest score first: {scores}"


def test_api_195c_limit_caps_the_list(anon_api_client):
    if _trending(anon_api_client)["total"] < 4:
        pytest.skip("fewer than 4 trending datasets")
    hits = _trending(anon_api_client, limit=3)["results"]
    assert len(hits) == 3, f"trending/datasets/?limit=3 lists {len(hits)} datasets"
