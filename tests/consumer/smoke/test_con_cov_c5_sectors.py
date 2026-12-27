# tests/consumer/smoke/test_con_cov_c5_sectors.py
#
# The /sectors listing against the `activeSectors` query it is built from:
#   - it opens with every active sector, by name;
#   - each sort option reorders the cards the way the API orders them;
#   - the search box narrows the cards to the sectors the API finds.
# Before this, /sectors was only checked for a header, a search box, a sort control and cards.

import os

import pytest
import requests

from pages.consumer.sector_detail_page import SectorDetailPage

pytestmark = [pytest.mark.smoke, pytest.mark.xdist_group("public-listings")]

BASE_URL = os.getenv("HOME_URL_DEV", "https://dev.civicdataspace.in").rstrip("/")
API_BASE_URL = os.getenv("API_BASE_URL", "https://dev.api.civicdataspace.in").rstrip("/")
QUERY = "query($o: SectorOrder, $f: SectorFilter) { activeSectors(order: $o, filters: $f) { slug name } }"
SORTS = {
    "Name Desc": {"name": "DESC"},
    "Dataset Count Asc": {"datasetCount": "ASC"},
    "Dataset Count Desc": {"datasetCount": "DESC"},
}


def _api_slugs(order=None, filters=None):
    resp = requests.post(f"{API_BASE_URL}/api/graphql", timeout=30,
                         json={"query": QUERY, "variables": {"o": order or {"name": "ASC"}, "f": filters or {}}})
    resp.raise_for_status()
    return [s["slug"] for s in resp.json()["data"]["activeSectors"]]


@pytest.fixture
def listing(driver):
    expected = _api_slugs()
    if len(expected) < 2:
        pytest.skip(f"fewer than 2 active sectors on {API_BASE_URL}")
    return SectorDetailPage(driver, timeout=30).open_listing(BASE_URL), expected


def test_con_cov_c5_sectors_open_by_name(listing):
    page, expected = listing
    shown = page.sector_slugs_when(lambda slugs: slugs == expected)
    assert shown == expected, f"{BASE_URL}/sectors lists {shown}, activeSectors by name is {expected}"


@pytest.mark.parametrize("label", SORTS)
def test_con_cov_c5_sectors_sort_reorders_the_cards(listing, label):
    page, _ = listing
    expected = _api_slugs(SORTS[label])
    shown = page.sort_sectors_by(label).sector_slugs_when(lambda slugs: slugs == expected)
    assert shown == expected, f"{BASE_URL}/sectors sorted '{label}' lists {shown}, the API orders {expected}"


def test_con_cov_c5_sectors_search_narrows_the_cards(listing):
    page, everything = listing
    word = everything[-1].split("-")[0][:4]
    expected = _api_slugs(filters={"search": word})
    if not expected or expected == everything:
        pytest.skip(f"searching {word!r} does not narrow the sectors on {API_BASE_URL}")
    shown = page.search_sectors(word).sector_slugs_when(lambda slugs: slugs == expected)
    assert shown == expected, f"{BASE_URL}/sectors searched {word!r} lists {shown}, the API finds {expected}"
