# tests/consumer/smoke/test_con_detail_back.py
#
# DataSpaceFrontend#572: a detail page's Back returns to the page the visitor came from,
# so a filtered listing comes back with its filter, not as the bare listing the old
# fixed link pointed at.

import os

import pytest

from pages.consumer.published_item_page import PublishedItemPage

pytestmark = [
    pytest.mark.smoke,
    pytest.mark.readonly,
    pytest.mark.deployed_pr("DataSpaceFrontend#572", site="HOME_URL_DEV"),
    pytest.mark.xdist_group("public-listings"),
]

BASE_URL = os.getenv("HOME_URL_DEV", "https://dev.civicdataspace.in")
QUERY = "data"


@pytest.mark.parametrize("path", ["datasets", "usecases", "collaboratives", "publications"])
def test_back_returns_to_the_filtered_listing(driver, path):
    page = PublishedItemPage(driver, timeout=30)
    page.open_listing(BASE_URL, path, query=QUERY)
    if not page.has_result(path):
        pytest.skip(f"/{path} lists nothing for {QUERY!r}")
    listing = driver.current_url
    page.open_first_result(path)
    landed = page.click_back()
    assert landed == listing, f"Back from a /{path} page went to {landed}, not the listing it came from ({listing})"
