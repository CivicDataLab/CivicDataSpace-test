# tests/consumer/smoke/test_con_route_sector_detail.py
#
# /sectors/<slug>, whose content had no test: a visitor opens /sectors, clicks a
# sector, and sees that sector's description and its first page of published
# datasets, in the order the search API returns them for that sector.

import os
import re

import pytest
import requests

from pages.consumer.sector_detail_page import SectorDetailPage

pytestmark = [pytest.mark.smoke, pytest.mark.readonly, pytest.mark.xdist_group("public-listings")]

BASE_URL = os.getenv("HOME_URL_DEV", "https://dev.civicdataspace.in").rstrip("/")
API_BASE_URL = os.getenv("API_BASE_URL", "https://dev.api.civicdataspace.in").rstrip("/")
PAGE_SIZE = 9


def _norm(text):
    return re.sub(r"\s+", " ", text or "").strip()


@pytest.fixture(scope="module")
def sectors():
    resp = requests.post(f"{API_BASE_URL}/api/graphql", json={"query": "{ sectors { name slug description } }"}, timeout=20)
    resp.raise_for_status()
    sectors = resp.json()["data"]["sectors"]
    if not sectors:
        pytest.skip(f"no sectors on {API_BASE_URL}")
    return sectors


def _first_page(sector_name, order="asc"):
    resp = requests.get(f"{API_BASE_URL}/api/search/dataset/",
                        params={"sectors": sector_name, "size": PAGE_SIZE, "page": 1, "sort": "recent", "order": order},
                        timeout=20)
    resp.raise_for_status()
    return resp.json()


def test_con_route_sector_page_shows_its_datasets(driver, sectors):
    page = SectorDetailPage(driver, timeout=30).open_listing(BASE_URL)
    listed = page.listed_sector_slugs()
    expected = {s["slug"] for s in sectors}
    assert listed == expected, f"{BASE_URL}/sectors lists {sorted(listed)}, the API has {sorted(expected)}"

    sector, api = next(((s, a) for s in sectors if (a := _first_page(s["name"]))["total"]), (None, None))
    if sector is None:
        pytest.skip(f"no sector on {API_BASE_URL} has a published dataset")
    page.open_sector(sector["slug"])
    url = driver.current_url

    description = _norm(sector["description"])
    assert description and description in _norm(page.text()), (
        f"{url} does not show sector {sector['slug']}'s description {description[:80]!r}"
    )
    shown = page.dataset_slugs()
    # Dev's page lists newest first; prod's (older) page takes the API's default,
    # oldest first. Either way it must be the API's first page, in that order.
    want = {o: [r.get("url_slug") or r["id"] for r in _first_page(sector["name"], o)["results"]] for o in ("desc", "asc")}
    assert shown in want.values(), (
        f"{url} lists datasets {shown}, the search API's first page for {sector['name']!r} is "
        f"{want['desc']} newest first or {want['asc']} oldest first"
    )
