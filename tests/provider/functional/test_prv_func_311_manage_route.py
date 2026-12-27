# tests/provider/functional/test_prv_func_311_manage_route.py
#
# /manage is still served and sends a signed-in user on to /manage/usecases, but use cases
# moved to the dashboard ("move Usecases from manage to dashboard") and that page is gone.
# Opening /manage must not end on a not-found page. Read-only.

import pytest

from pages.provider.route_l_routes_page import RouteLPage

pytestmark = pytest.mark.functional

NOT_FOUND = "This page could not be found"


def test_prv_func_311_manage_does_not_end_on_not_found(driver, base_url, logged_in_provider):
    page = RouteLPage(driver)
    url = f"{base_url.rstrip('/')}/manage"
    text = page.settle(url, NOT_FOUND, timeout=20)  # a working /manage never shows it, so this waits the full 20s
    assert NOT_FOUND not in text, f"{url} ended on a not-found page at {driver.current_url}"
