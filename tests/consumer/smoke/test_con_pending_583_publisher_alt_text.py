# tests/consumer/smoke/test_con_pending_583_publisher_alt_text.py
#
# Pending: covers open CivicDataLab/DataSpaceFrontend#583 (head `218cf8ef`),
# "Fix wizard focus, improve card alt text, and update sitemaps": "the
# publisher icon's alt text is now the publisher's name, not just 'Published
# by'" (the PR's own description).
#
# The real bug is one level deeper than that sentence suggests, and it is
# opub-ui's, not just this repo's: opub-ui's <Card> footer-chip logo
# hardcodes `alt="Logo"` for every chip shown (ignoring both `tooltip` and
# `label`) through 0.6.9. #583 bumps opub-ui to 0.7.0, where the same img
# renders `alt={tooltip||label}`, and separately adds a `tooltip` (the
# organization's or individual's name) to the "Published by" chip on
# app/[locale]/(user)/components/Datasets.tsx and several sibling listing
# components that previously passed no tooltip at all. Both halves are
# needed: the library bump alone would make alt fall back to `label`
# ("Published by"), not the name.
#
# Confirmed live against dev (2026-12-16, pre-merge, opub-ui 0.6.9): the
# /datasets listing's first card has a publisher-logo <img alt="Logo" ...>,
# literally the word "Logo", regardless of the organization. That's the red
# baseline. pending_pr skips this test until #583 merges, so CI only runs it
# once a real name is there instead.
#
# The expected name is read from the SAME dataset the page actually shows
# first (matched by its url_slug, from the card's own href), not from a
# separately-fetched "first page" -- so this does not depend on matching the
# search API's sort/order to whatever the listing requests (#583 also change
# the initial `order` the listing sends).

import pytest
import requests

from pages.consumer.published_item_page import PublishedItemPage

pytestmark = [pytest.mark.smoke, pytest.mark.pending_pr("DataSpaceFrontend#583"), pytest.mark.xdist_group("public-listings")]

import os

API_BASE_URL = os.getenv("API_BASE_URL", "https://dev.api.civicdataspace.in").rstrip("/")


def _slug(href):
    return href.rstrip("/").rsplit("/", 1)[-1]


@pytest.fixture(scope="module")
def dataset_by_slug():
    """url_slug -> search result, from both the pre-#583 and post-#583 default sort,
    so whichever one the live listing's first card turns out to be is covered."""
    by_slug = {}
    for params in ({"sort": "recent", "size": 100, "page": 1},
                    {"sort": "recent", "order": "desc", "size": 100, "page": 1}):
        resp = requests.get(f"{API_BASE_URL}/api/search/dataset/", params=params, timeout=20)
        resp.raise_for_status()
        for r in resp.json().get("results", []):
            if r.get("url_slug"):
                by_slug[r["url_slug"]] = r
    if not by_slug:
        pytest.skip("no published datasets on this environment to test against")
    return by_slug


def test_first_dataset_cards_publisher_alt_is_the_publishers_name(driver, base_url, dataset_by_slug):
    page = PublishedItemPage(driver, timeout=30)
    page.open_listing(base_url, "datasets")
    href, alt = page.first_result_logo("datasets")

    slug = _slug(href)
    record = dataset_by_slug.get(slug)
    if not record and slug.startswith("zz-auto-"):
        pytest.skip(f"first card {slug!r} is a provider test's dataset, published or deleted while this ran")
    assert record, f"first card {href} (slug {slug!r}) is not in the search API's results"

    expected = (record["user"]["name"] if record.get("is_individual_dataset") else
                (record.get("organization") or {}).get("name"))
    assert expected, f"dataset {slug!r} has no publisher name to compare against: {record}"

    assert alt == expected, (
        f"first /datasets card's publisher logo alt is {alt!r}, expected the publisher's "
        f"name {expected!r} (dataset {slug!r})"
    )
