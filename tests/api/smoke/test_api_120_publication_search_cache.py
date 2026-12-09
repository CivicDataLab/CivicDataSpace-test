# tests/api/smoke/test_api_120_publication_search_cache.py
#
# DataSpaceBackend#373: /api/search/publication/ caches each result set for an
# hour, keyed on the request plus a global version that writers must bump
# (api.utils.search_cache.invalidate_search_cache). On prod nobody had saved
# anything since the listing URL was cached empty, so two published
# publications showed "No publications found" until the version was bumped by
# hand. DataSpaceBackend#374 bumps it on publish and unpublish; delete and
# edit-while-published still don't.
#
# Each test caches an answer for a unique query, changes the publication, and
# asks the same URL again. A bump from anyone else in between would hide a bug,
# so the gaps are listed in known_failures.txt and an unexpected pass is
# reported rather than trusted. Writes to dev only; cleans up after itself.

import pytest
import requests

from tests.api import publications as pub

pytestmark = [pytest.mark.api, pytest.mark.functional]


@pytest.fixture
def owner(graphql_client_for):
    return graphql_client_for(1)


@pytest.fixture
def draft(owner):
    fields = pub.complete_fields(owner)
    data = pub.create(owner, **fields)
    yield data
    pub.delete(owner, data["id"])  # no-op once it's gone


def _token(title):
    """Search matches whole words, so query on the unique hex tail, not the shared prefix."""
    return title.rsplit(" ", 1)[-1]


def _total(api_base_url, title):
    """Same URL shape as the /publications page."""
    query = _token(title)
    resp = requests.get(
        f"{api_base_url}/api/search/publication/",
        params={"query": query, "page": 1, "size": 9, "sort": "recent"},
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["total"]


def test_publishing_shows_up_in_a_listing_cached_empty(owner, draft, api_base_url):
    title = draft["title"]
    assert _total(api_base_url, title) == 0, "a draft must not be searchable"  # caches the empty answer
    assert pub.publish(owner, draft["id"])["success"]
    assert _total(api_base_url, title) == 1, "published, but the cached empty listing was served (#373)"


def test_unpublishing_drops_it_from_a_listing_cached_full(owner, draft, api_base_url):
    title = draft["title"]
    assert pub.publish(owner, draft["id"])["success"]
    assert _total(api_base_url, title) == 1  # caches the full answer
    assert pub.unpublish(owner, draft["id"])["success"]
    assert _total(api_base_url, title) == 0, "unpublished, but the cached listing still shows it (#373)"


def test_deleting_drops_it_from_a_listing_cached_full(owner, draft, api_base_url):
    title = draft["title"]
    assert pub.publish(owner, draft["id"])["success"]
    assert _total(api_base_url, title) == 1
    assert pub.delete(owner, draft["id"])["success"]
    assert _total(api_base_url, title) == 0, "deleted, but the cached listing still shows it (#373)"


def test_renaming_a_published_one_updates_a_listing_cached_under_the_old_title(owner, draft, api_base_url):
    old_title = draft["title"]
    assert pub.publish(owner, draft["id"])["success"]
    assert _total(api_base_url, old_title) == 1
    payload = pub.update(owner, draft["id"], title=pub.unique_title("renamed"))
    assert payload["success"], payload["errors"]
    assert _total(api_base_url, old_title) == 0, "renamed, but the cached listing still matches the old title (#373)"
