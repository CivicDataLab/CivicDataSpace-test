# tests/consumer/smoke/test_con_route_listings.py
#
# The /datasets, /usecases and /collaboratives listings a visitor reaches from the
# header, checked against the search API: the pager counts the API's published
# total, every card is a published record, and the first card opens a page with
# that record's title. Before this the listings were only checked for "has cards".

import math
import os
import re
from urllib.parse import urlparse

import pytest
import requests

from pages.consumer.published_item_page import PublishedItemPage

pytestmark = [pytest.mark.smoke, pytest.mark.xdist_group("public-listings")]

BASE_URL = os.getenv("HOME_URL_DEV", "https://dev.civicdataspace.in").rstrip("/")
API_BASE_URL = os.getenv("API_BASE_URL", "https://dev.api.civicdataspace.in").rstrip("/")
PAGE_SIZE = 9


def _slug(href):
    return urlparse(href).path.rstrip("/").rsplit("/", 1)[-1]


@pytest.mark.parametrize("kind,path", [("dataset", "datasets"), ("usecase", "usecases"), ("collaborative", "collaboratives")])
def test_con_route_listing_matches_the_search_api(driver, kind, path):
    resp = requests.get(f"{API_BASE_URL}/api/search/{kind}/", params={"size": 1000}, timeout=30)
    resp.raise_for_status()
    api = resp.json()
    if not api["total"]:
        pytest.skip(f"no published {kind} on {API_BASE_URL}")
    by_key = {str(r[k]): r for r in api["results"] for k in ("url_slug", "slug", "id") if r.get(k)}

    page = PublishedItemPage(driver, timeout=30).open_listing(BASE_URL, path)
    url = driver.current_url
    pager = re.search(r"Page 1 of (\d+)", page.text())
    want_pages = math.ceil(api["total"] / PAGE_SIZE)
    assert pager and int(pager.group(1)) == want_pages, (
        f"{url} shows {pager.group(0) if pager else 'no pager'}, the API's {api['total']} published {kind}s make {want_pages} pages"
    )
    cards = page.result_hrefs(path)
    assert cards, f"{url} shows no {kind} cards though the API has {api['total']}"
    unknown = sorted(h for h in cards if _slug(h) not in by_key)
    assert not unknown, f"{url} links {kind}s the search API does not list as published: {unknown}"

    page.open_first_result(path)
    record = by_key[_slug(driver.current_url)] if _slug(driver.current_url) in by_key else None
    assert record, f"the first {kind} card on {url} opened {driver.current_url}, which the API does not list"
    title = record["title"].strip()
    assert page.shows(title, timeout=30), f"{driver.current_url} ({kind} {record['id']}) does not show its title {title!r}"
