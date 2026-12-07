# tests/api/smoke/test_api_120_publication_search_cache_invalidation.py
#
# Covers DataSpaceBackend#374 (fixes #373): publishing or unpublishing a
# publication bumps the shared search-results cache version, the same as
# dataset/use case/collaborative signals already do. Before the fix, the
# `/api/search/publication/` response for a given set of params was cached
# for up to an hour (api/views/paginated_elastic_view.py), so a listing
# request made just before a publish kept returning the pre-publish page for
# up to an hour afterwards, even though the publication was genuinely
# indexed and publicly readable.
#
# Both tests reuse the exact same request params twice (same query, page,
# size, sort, filters) so the second call hits the same pre-publish cache
# entry unless the version bump forces a fresh one -- a unique per-run query
# string would dodge the cache entirely and prove nothing.

import time

import requests

import pytest

from tests.api import publications as pub

pytestmark = [pytest.mark.api, pytest.mark.smoke, pytest.mark.regression]

SEARCH_PARAMS = {"query": "", "page": 1, "size": 1, "sort": "alphabetical"}


@pytest.fixture
def owner(graphql_client_for):
    return graphql_client_for(1)


def _search(api_base_url):
    resp = requests.get(f"{api_base_url}/api/search/publication/", params=SEARCH_PARAMS, timeout=30)
    resp.raise_for_status()
    return resp.json()


def test_publish_is_reflected_in_search_without_waiting_for_the_cache_to_expire(owner, api_base_url):
    """Warm the cache for a fixed set of params, publish, then re-issue the
    exact same request. The total must move immediately -- before the fix it
    kept returning the warmed, pre-publish total for up to an hour."""
    before = _search(api_base_url)
    total_before = before["total"]

    data = pub.create(owner, **pub.complete_fields(owner))
    try:
        assert pub.publish(owner, data["id"])["success"]
        # Elasticsearch indexing on dev is async; the signal's refresh=True
        # makes the write visible immediately, but give the index a moment.
        time.sleep(2)

        after = _search(api_base_url)
        assert after["total"] > total_before, (
            f"search total did not move after publishing ({total_before} -> {after['total']}); "
            "the cached pre-publish page is still being served"
        )
    finally:
        pub.delete(owner, data["id"])


def test_unpublish_is_reflected_in_search_without_waiting_for_the_cache_to_expire(owner, api_base_url):
    """Same shape in reverse: unpublish must drop the total immediately, not
    after the cached page expires."""
    fields = pub.complete_fields(owner)
    data = pub.create(owner, **fields)
    assert pub.publish(owner, data["id"])["success"]
    time.sleep(2)
    try:
        before = _search(api_base_url)
        total_before = before["total"]
        assert total_before > 0, "nothing published to search over"

        assert pub.unpublish(owner, data["id"])["success"]
        time.sleep(2)

        after = _search(api_base_url)
        assert after["total"] < total_before, (
            f"search total did not move after unpublishing ({total_before} -> {after['total']}); "
            "the cached published-page is still being served"
        )
    finally:
        pub.delete(owner, data["id"])
