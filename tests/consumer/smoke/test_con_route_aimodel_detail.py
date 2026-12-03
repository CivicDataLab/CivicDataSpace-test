# tests/consumer/smoke/test_con_route_aimodel_detail.py
#
# /aimodels/<slug> for a visitor: there is no AI model listing page, so the way in
# is /search narrowed to AI models (where the detail page's breadcrumb points).
# The first result must be a public model the AI model search API lists, and its
# page must show that model's display name, publisher and model type.

import os

import pytest
import requests

from pages.consumer.search_page import SearchPage

pytestmark = [pytest.mark.smoke, pytest.mark.readonly]

BASE_URL = os.getenv("HOME_URL_DEV", "https://dev.civicdataspace.in").rstrip("/")
API_BASE_URL = os.getenv("API_BASE_URL", "https://dev.api.civicdataspace.in").rstrip("/")


def test_con_route_aimodel_page_shows_the_model(driver):
    resp = requests.get(f"{API_BASE_URL}/api/search/aimodel/", params={"size": 1000}, timeout=30)
    resp.raise_for_status()
    models = {str(m.get("url_slug") or m["id"]): m for m in resp.json()["results"]}
    if not models:
        pytest.skip(f"no public AI model on {API_BASE_URL}")

    # Not a zz-auto model: the suite creates and deletes those while this runs.
    stable = {s: m for s, m in models.items() if not (m.get("display_name") or m["name"]).startswith("zz-auto")}
    if not stable:
        pytest.skip(f"no stable public AI model on {API_BASE_URL}")
    slug, model = next(iter(stable.items()))
    href = f"{BASE_URL}/aimodels/{slug}"
    page = SearchPage(driver, timeout=30)
    page.visit(href)

    who = f"{href} (AI model {model['id']})"
    name = (model.get("display_name") or model["name"]).strip()
    assert page.shows(name), f"{who} does not show its name {name!r}"
    publisher = ((model.get("organization") or {}).get("name") or (model.get("user") or {}).get("name") or "").strip()
    assert publisher and publisher in page.text(), f"{who} does not show its publisher {publisher!r}"
    model_type = model["model_type"].replace("_", " ").title()
    assert model_type in page.text(), f"{who} does not show its model type {model_type!r}"
