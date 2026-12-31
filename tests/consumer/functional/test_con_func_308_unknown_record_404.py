# tests/consumer/functional/test_con_func_308_unknown_record_404.py
#
# An id or slug that matches no record shows the site's own not-found page,
# answered with HTTP 404, for every published-item detail route
# (DataSpaceFrontend#569: `nullIfMissing` turns an unknown-record GraphQL
# error into Next.js `notFound()` on datasets, use cases, collaboratives,
# AI models and publications). Before it, the pages answered 200. Events do the same.
#
# Fully anonymous: nothing is created, published or unpublished, so this
# needs no provider credentials.

import pytest
import requests

from pages.consumer.published_item_page import DETAIL_PATHS, PublishedItemPage

pytestmark = [pytest.mark.functional]

UNKNOWN_UUID = "00000000-0000-0000-0000-000000000000"
UNKNOWN_SLUG = "test-sync-does-not-exist-zz9"

CASES = [
    ("dataset", UNKNOWN_UUID),
    ("usecase", UNKNOWN_SLUG),
    ("collaborative", UNKNOWN_SLUG),
    ("aimodel", UNKNOWN_UUID),
    ("publication", UNKNOWN_SLUG),
    ("event", UNKNOWN_SLUG),
]
IDS = [c[0] for c in CASES]


@pytest.fixture
def page(driver):
    return PublishedItemPage(driver)


@pytest.mark.parametrize("kind, key", CASES, ids=IDS)
def test_unknown_record_answers_404(base_url, kind, key):
    url = f"{base_url.rstrip('/')}/{DETAIL_PATHS[kind]}/{key}"
    status = requests.get(url, timeout=60).status_code
    assert status == 404, f"{url} answered {status}, not 404"


@pytest.mark.parametrize("kind, key", CASES, ids=IDS)
def test_unknown_record_shows_not_found(page, base_url, kind, key):
    page.open_detail(base_url, kind, key)
    assert page.is_not_found(), (
        f"{kind} detail page for an unknown id/slug did not show a "
        f"not-found page: {page.text()[:300]!r}"
    )
