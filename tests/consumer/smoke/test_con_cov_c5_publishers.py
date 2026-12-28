# tests/consumer/smoke/test_con_cov_c5_publishers.py
#
# The /publishers listing against the `getPublishers` query it is built from: each tab
# links every publisher of its kind and nothing else (All = organizations + people).
# Before this, the tabs were only checked for having a card to open.

import os
import re
from urllib.parse import unquote, urlparse

import pytest
import requests

from pages.consumer.publishers_page import PublishersPage

pytestmark = [pytest.mark.smoke, pytest.mark.xdist_group("public-listings")]

BASE_URL = os.getenv("HOME_URL_DEV", "https://dev.civicdataspace.in").rstrip("/")
API_BASE_URL = os.getenv("API_BASE_URL", "https://dev.api.civicdataspace.in").rstrip("/")
QUERY = "{ getPublishers { __typename ... on TypeOrganization { id } ... on TypeUser { id } } }"
KINDS = {"org": {"TypeOrganization"}, "ind": {"TypeUser"}, "all": {"TypeOrganization", "TypeUser"}}


def _card_key(href):
    """('TypeOrganization' | 'TypeUser', id) from /publishers/organization/<name>_<id> or /publishers/<name>_<id>."""
    path = unquote(urlparse(href).path)
    kind = "TypeOrganization" if "/publishers/organization/" in path else "TypeUser"
    return kind, re.search(r"_(\d+)$", path).group(1)


@pytest.fixture(scope="module")
def publishers():
    resp = requests.post(f"{API_BASE_URL}/api/graphql", json={"query": QUERY}, timeout=30)
    resp.raise_for_status()
    found = resp.json()["data"]["getPublishers"]
    if not found:
        pytest.skip(f"no publishers on {API_BASE_URL}")
    return {(p["__typename"], str(p["id"])) for p in found}


@pytest.mark.parametrize("view", KINDS)
def test_con_cov_c5_publisher_tab_links_every_publisher_of_its_kind(driver, publishers, view):
    page = PublishersPage(driver, timeout=30)
    page.visit(f"{BASE_URL}/publishers")
    shown = [_card_key(h) for h in page.publisher_hrefs(view)]
    expected = {p for p in publishers if p[0] in KINDS[view]}
    assert len(shown) == len(set(shown)), f"/publishers '{view}' tab shows a publisher twice: {sorted(shown)}"
    assert set(shown) == expected, (
        f"/publishers '{view}' tab: missing {sorted(expected - set(shown))[:5]}, extra {sorted(set(shown) - expected)[:5]}")
