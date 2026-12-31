# tests/consumer/smoke/test_con_route_search.py
#
# The unified /search page, which had no test: a visitor types into the home page
# search bar and lands on /search. The type tabs must show the counts the search
# API returns for the same query, and every result must be one the API returned.

import os
from urllib.parse import parse_qsl, urlparse

import pytest
import requests

from pages.consumer.search_page import SearchPage

pytestmark = [pytest.mark.smoke, pytest.mark.readonly, pytest.mark.xdist_group("public-listings")]

BASE_URL = os.getenv("HOME_URL_DEV", "https://dev.civicdataspace.in").rstrip("/")
API_BASE_URL = os.getenv("API_BASE_URL", "https://dev.api.civicdataspace.in").rstrip("/")
TAB_TYPES = {"Datasets": "dataset", "Use Cases": "usecase", "AI Models": "aimodel", "Publications": "publication",
             "Events": "event", "Collaboratives": "collaborative", "Publishers": "publisher"}


@pytest.fixture(scope="module")
def dataset_title():
    resp = requests.get(f"{API_BASE_URL}/api/search/dataset/", params={"size": 1}, timeout=20)
    resp.raise_for_status()
    results = resp.json().get("results", [])
    if not results:
        pytest.skip(f"no published dataset on {API_BASE_URL}")
    return results[0]["title"].strip()


def _page_and_api(driver, title):
    """What /search shows for title and what the API returns for the same query, read back to back."""
    page = SearchPage(driver, timeout=30).search_from_home(BASE_URL, title)
    url = driver.current_url
    params = dict(parse_qsl(urlparse(url).query))
    assert params.get("query") == title, f"Searching {title!r} from home opened {url}"
    params.update(size=120, page=1)
    resp = requests.get(f"{API_BASE_URL}/api/search/unified/", params=params, timeout=30)
    resp.raise_for_status()
    api = resp.json()
    shown = page.tab_counts()
    expected = {t: n for t, n in api.get("aggregations", {}).get("types", {}).items() if n}
    return page, url, api, shown, expected


def test_con_route_search_from_home_matches_the_search_api(driver, dataset_title):
    # Tests running alongside publish and unpublish their own records, so a count can change between
    # the two reads. Read both again; a real mismatch is still there on the third try.
    for _ in range(3):
        page, url, api, counts, expected = _page_and_api(driver, dataset_title)
        shown = {TAB_TYPES[label]: n for label, n in counts.items() if label != "All"}
        if counts.get("All") == api["total"] and shown == expected:
            break
    assert counts.get("All") == api["total"], f"{url}: All tab shows {counts.get('All')}, the API has {api['total']}"
    assert shown == expected, f"{url}: type tabs show {shown}, the API counts {expected}"

    hrefs = page.result_hrefs()
    assert hrefs, f"{url}: no results shown for {dataset_title!r} though the API has {api['total']}"
    keys = {str(r.get(k)) for r in api["results"] for k in ("url_slug", "slug", "id") if r.get(k)}
    unknown = sorted(h for h in hrefs if urlparse(h).path.rstrip("/").rsplit("/", 1)[-1] not in keys)
    assert not unknown, f"{url}: results the API did not return for {dataset_title!r}: {unknown[:5]}"
