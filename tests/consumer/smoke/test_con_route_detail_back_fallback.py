# tests/consumer/smoke/test_con_route_detail_back_fallback.py
#
# DataSpaceFrontend#572: Back on a detail page goes back in history, and when the
# page was opened directly (a shared link in a new tab, no earlier page) it falls
# back to that entity's listing instead of doing nothing.

import os
from urllib.parse import urlparse

import pytest
import requests

from pages.consumer.published_item_page import DETAIL_PATHS, PublishedItemPage

pytestmark = [
    pytest.mark.smoke,
    pytest.mark.deployed_pr("DataSpaceFrontend#572", site="HOME_URL_DEV"),
]

BASE_URL = os.getenv("HOME_URL_DEV", "https://dev.civicdataspace.in").rstrip("/")
API_BASE_URL = os.getenv("API_BASE_URL", "https://dev.api.civicdataspace.in").rstrip("/")


def _first_published(kind):
    resp = requests.get(f"{API_BASE_URL}/api/search/{kind}/", params={"size": 1}, timeout=20)
    resp.raise_for_status()
    results = resp.json().get("results", [])
    if not results:
        pytest.skip(f"no published {kind} on {API_BASE_URL}")
    return results[0]


@pytest.mark.parametrize("kind", ["dataset", "usecase", "collaborative", "publication"])
def test_con_route_back_without_history_opens_the_listing(driver, kind):
    item = _first_published(kind)
    key = item["id"] if kind == "dataset" else item.get("url_slug") or item["id"]
    page = PublishedItemPage(driver, timeout=30).open_detail_without_history(BASE_URL, kind, key, item["title"].strip())
    detail = driver.current_url
    assert not page.is_not_found(), f"{detail} ({kind} {item['id']}) shows not found"
    assert page.history_length() == 1, f"{detail}: the fresh tab already has {page.history_length()} history entries"
    landed = page.click_back()
    listing = f"/{DETAIL_PATHS[kind]}"
    assert urlparse(landed).path.rstrip("/") == listing, (
        f"Back on {detail} ({kind} {item['id']}), opened with no history, went to {landed}, not {BASE_URL}{listing}"
    )
