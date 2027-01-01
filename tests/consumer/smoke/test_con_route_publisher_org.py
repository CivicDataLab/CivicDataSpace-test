# tests/consumer/smoke/test_con_route_publisher_org.py
#
# /publishers/organization/<name>_<id>, whose content had no test: a visitor opens
# /publishers, clicks an organisation, and sees its name, description and the
# dataset and use case counts the publisher search API has for it. Its Datasets
# tab lists that many datasets, all of them published.

import os
import re
from urllib.parse import urlparse

import pytest
import requests

from pages.consumer.publisher_org_page import PublisherOrgPage

pytestmark = [pytest.mark.smoke, pytest.mark.readonly]

BASE_URL = os.getenv("HOME_URL_DEV", "https://dev.civicdataspace.in").rstrip("/")
API_BASE_URL = os.getenv("API_BASE_URL", "https://dev.api.civicdataspace.in").rstrip("/")
MAX_DATASETS = 50


def _norm(text):
    return re.sub(r"\s+", " ", text or "").strip()


def _search(kind, **params):
    resp = requests.get(f"{API_BASE_URL}/api/search/{kind}/", params=params, timeout=30)
    resp.raise_for_status()
    return resp.json()


# Parallel tests publish and unpublish records between the two reads; a real mismatch fails every try
@pytest.mark.flaky(reruns=2, reruns_delay=2, only_rerun="AssertionError")
def test_con_route_publisher_org_page_matches_the_api(driver):
    orgs = {str(r["id"]): r for r in _search("publisher", size=500)["results"] if r["publisher_type"] == "organization"}
    page = PublisherOrgPage(driver, timeout=30).open_listing(BASE_URL)
    card = next((h for h in page.org_card_hrefs()
                 if (o := orgs.get(h.rsplit("_", 1)[-1])) and 0 < o["published_datasets_count"] <= MAX_DATASETS), None)
    if card is None:
        pytest.skip(f"no organisation card on {BASE_URL}/publishers has 1-{MAX_DATASETS} published datasets")
    org = orgs[card.rsplit("_", 1)[-1]]
    page.open_card(card)
    url = driver.current_url
    who = f"{url} (organisation {org['id']} {org['name']!r})"

    text = _norm(page.text())
    assert _norm(org["name"]) in text, f"{who} does not show the organisation's name"
    if _norm(org["description"]):
        assert _norm(org["description"]) in text, f"{who} does not show its description {org['description'][:80]!r}"
    counts = page.counts()
    want = {"Datasets": org["published_datasets_count"], "Use Cases": org["published_usecases_count"]}
    shown = {k: counts.get(k) for k in want}
    assert shown == want, f"{who} shows counts {shown}, the publisher API has {want}"

    hrefs = page.open_datasets_tab(org["published_datasets_count"]).dataset_hrefs()
    assert len(hrefs) == org["published_datasets_count"], (
        f"{who} Datasets tab lists {len(hrefs)} datasets, the publisher API counts {org['published_datasets_count']}"
    )
    published = _search("dataset", size=1000)
    keys = {str(r.get(k)) for r in published["results"] for k in ("url_slug", "id") if r.get(k)}
    unpublished = sorted(h for h in hrefs if urlparse(h).path.rstrip("/").rsplit("/", 1)[-1] not in keys)
    assert not unpublished, f"{who} Datasets tab links datasets the search API does not list as published: {unpublished}"
