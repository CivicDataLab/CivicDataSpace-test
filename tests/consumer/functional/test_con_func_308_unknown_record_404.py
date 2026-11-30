# tests/consumer/functional/test_con_func_308_unknown_record_404.py
#
# An id or slug that matches no record shows the site's own not-found page,
# not a blank or generic error page, for every published-item detail route
# (DataSpaceFrontend#569: `nullIfMissing` turns an unknown-record GraphQL
# error into Next.js `notFound()` on datasets, use cases, collaboratives,
# AI models and publications).
#
# Fully anonymous: nothing is created, published or unpublished, so this
# needs no provider credentials.

import pytest

from pages.consumer.published_item_page import PublishedItemPage

pytestmark = [pytest.mark.functional]

UNKNOWN_UUID = "00000000-0000-0000-0000-000000000000"
UNKNOWN_SLUG = "test-sync-does-not-exist-zz9"

CASES = [
    ("dataset", UNKNOWN_UUID),
    ("usecase", UNKNOWN_SLUG),
    ("collaborative", UNKNOWN_SLUG),
    ("aimodel", UNKNOWN_UUID),
    ("publication", UNKNOWN_SLUG),
]


@pytest.fixture
def page(driver):
    return PublishedItemPage(driver)


@pytest.mark.parametrize("kind, key", CASES, ids=[c[0] for c in CASES])
def test_unknown_record_shows_not_found(page, base_url, kind, key):
    # expect_text is a sentinel that can never appear, so open_detail's wait
    # only ends early on a NOT_FOUND_TEXTS match (or times out showing
    # whatever the page actually rendered).
    page.open_detail(base_url, kind, key, "\u0000never")
    assert page.is_not_found(), (
        f"{kind} detail page for an unknown id/slug did not show a "
        f"not-found page: {page.text()[:300]!r}"
    )
