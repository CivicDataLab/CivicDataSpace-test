# tests/consumer/smoke/test_con_route_chart.py
#
# /chart, the public demo page, had no test: it draws three ECharts (bar, line,
# stacked) from fixed data, one Leaflet map of Assam's 33 districts, and a Share
# button under each. Readonly, no login, safe on prod.

import os

import pytest

from pages.consumer.route_n_chart_page import RouteNChartPage

pytestmark = [pytest.mark.smoke, pytest.mark.readonly]

BASE_URL = os.getenv("HOME_URL_DEV", "https://dev.civicdataspace.in").rstrip("/")
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
STACKED_SERIES = ["Email", "Union Ads", "Video Ads", "Direct", "Search Engine"]
ASSAM_DISTRICTS = 33


def test_con_route_chart_draws_demo_charts_and_map(driver):
    page = RouteNChartPage(driver, timeout=30).open(BASE_URL)
    url = driver.current_url

    assert page.chart_count() == 3, f"{url} draws {page.chart_count()} charts, expected bar, line and stacked"
    labels = page.chart_labels()
    assert labels.count("Mon") == 3 and labels.count("Sun") == 3, (
        f"{url}: each chart should label its x axis {DAYS}, labels seen: {labels}")
    missing = [s for s in STACKED_SERIES if s not in labels]
    assert not missing, f"{url}: stacked chart legend lacks {missing}, labels seen: {labels}"

    assert page.map_count() == 1, f"{url} shows {page.map_count()} maps, expected 1"
    assert page.map_region_count() >= ASSAM_DISTRICTS, (
        f"{url}: map draws {page.map_region_count()} regions, Assam has {ASSAM_DISTRICTS} districts")
    assert page.share_button_count() == 4, f"{url} has {page.share_button_count()} Share buttons, expected one per chart and map"
