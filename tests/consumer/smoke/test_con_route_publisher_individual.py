# tests/consumer/smoke/test_con_route_publisher_individual.py
#
# /publishers/<name>_<id>, an individual publisher's page, whose content had no
# test: a visitor opens /publishers, clicks a person, and sees their name, bio and
# the dataset and use case counts the publisher search API has. The Use Cases tab
# lists that many use cases, all of them published.

import os
import re
from urllib.parse import urlparse

import pytest
import requests

from pages.consumer.publisher_org_page import PublisherOrgPage

pytestmark = [pytest.mark.smoke, pytest.mark.readonly]

BASE_URL = os.getenv("HOME_URL_DEV", "https://dev.civicdataspace.in").rstrip("/")
API_BASE_URL = os.getenv("API_BASE_URL", "https://dev.api.civicdataspace.in").rstrip("/")
MAX_USECASES = 30


def _norm(text):
    return re.sub(r"\s+", " ", text or "").strip()


def _search(kind, **params):
    resp = requests.get(f"{API_BASE_URL}/api/search/{kind}/", params=params, timeout=30)
    resp.raise_for_status()
    return resp.json()


# Parallel tests publish and unpublish records between the two reads; a real mismatch fails every try
@pytest.mark.flaky(reruns=2, reruns_delay=2, only_rerun="AssertionError")
def test_con_route_individual_publisher_page_matches_the_api(driver):
    people = {str(r["id"]): r for r in _search("publisher", size=500)["results"] if r["publisher_type"] == "user"}
    page = PublisherOrgPage(driver, timeout=30).open_listing(BASE_URL)
    card = next((h for h in page.individual_card_hrefs()
                 if (p := people.get(h.rsplit("_", 1)[-1])) and 0 < p["published_usecases_count"] <= MAX_USECASES), None)
    if card is None:
        pytest.skip(f"no individual publisher card on {BASE_URL}/publishers has 1-{MAX_USECASES} published use cases")
    person = people[card.rsplit("_", 1)[-1]]
    page.open_card(card)
    url = driver.current_url
    who = f"{url} (user {person['id']} {person['name']!r})"

    text = _norm(page.text())
    assert _norm(person["name"]) in text, f"{who} does not show the publisher's name"
    if _norm(person.get("bio")):
        assert _norm(person["bio"]) in text, f"{who} does not show their bio {person['bio'][:80]!r}"
    counts = page.counts()
    want = {"Datasets": person["published_datasets_count"], "Use Cases": person["published_usecases_count"]}
    shown = {k: counts.get(k) for k in want}
    assert shown == want, f"{who} shows counts {shown}, the publisher API has {want}"

    hrefs = page.usecase_hrefs(person["published_usecases_count"])
    assert len(hrefs) == person["published_usecases_count"], (
        f"{who} Use Cases tab lists {len(hrefs)} use cases, the publisher API counts {person['published_usecases_count']}"
    )
    published = _search("usecase", size=1000)
    keys = {str(r.get(k)) for r in published["results"] for k in ("url_slug", "id") if r.get(k)}
    unpublished = sorted(h for h in hrefs if urlparse(h).path.rstrip("/").rsplit("/", 1)[-1] not in keys)
    assert not unpublished, f"{who} Use Cases tab links use cases the search API does not list as published: {unpublished}"
