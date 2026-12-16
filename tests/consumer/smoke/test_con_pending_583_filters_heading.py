# tests/consumer/smoke/test_con_pending_583_filters_heading.py
#
# Pending: covers open CivicDataLab/DataSpaceFrontend#583 (head `218cf8ef`),
# "Fix wizard focus, improve card alt text, and update sitemaps": the
# "Filters" panel heading on the /datasets and /events listings becomes a
# real <h2> (`Filter.tsx` / `EventsListing.tsx`'s `EventFilters`), instead of
# a plain <span> with no place in the heading hierarchy.
#
# Confirmed live against dev (2026-12-16, pre-merge): on both listings the
# "Filters" text renders as a bare <span>, and the page has zero <h2>
# elements. That's the red baseline; pending_pr skips this test until #583
# merges, so CI only runs it once the heading actually exists.
#
# Both listings are reached without logging in, so this needs no credentials.

import pytest
from selenium.webdriver.support.ui import WebDriverWait

from pages.consumer.published_item_page import PublishedItemPage

pytestmark = [pytest.mark.smoke, pytest.mark.pending_pr("DataSpaceFrontend#583")]


def _filters_heading_tag(driver):
    """Tag name of the element whose own text is exactly 'Filters', or None."""
    return driver.execute_script("""
        const els = [...document.querySelectorAll('body *')]
            .filter(el => el.children.length === 0 && el.textContent.trim() === 'Filters');
        return els.length ? els[0].tagName.toLowerCase() : null;
    """)


@pytest.mark.parametrize("path", ["datasets", "events"])
def test_filters_panel_heading_is_h2(driver, base_url, path):
    page = PublishedItemPage(driver, timeout=30)
    page.open_listing(base_url, path)
    WebDriverWait(driver, 15).until(lambda d: _filters_heading_tag(d) is not None)

    tag = _filters_heading_tag(driver)
    assert tag == "h2", f"/{path}'s 'Filters' panel heading is a <{tag}>, expected <h2>"
