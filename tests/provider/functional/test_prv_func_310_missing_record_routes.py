# tests/provider/functional/test_prv_func_310_missing_record_routes.py
#
# A signed-in user opening a publication, event or AI model route for a record that does
# not exist must be told so, not handed an empty editor for it. The previews already say
# "Publication not found." / "Could not load this event."; the edit steps show a blank
# "Untitled ..." form (DataSpaceFrontend card pending, see known_failures.txt). Read-only.

import pytest

from pages.provider.route_j_page import RouteJPage
from pages.provider.route_l_routes_page import RouteLPage

pytestmark = pytest.mark.functional

ZERO = "00000000-0000-0000-0000-000000000000"
MISSING = ("not found", "could not load", "does not exist")
ROUTES = [f"publications/preview/{ZERO}", f"publications/edit/{ZERO}/details", f"publications/edit/{ZERO}/publish",
          f"events/edit/{ZERO}/preview", f"events/edit/{ZERO}/details", "aimodels/edit/999999999/details"]


@pytest.fixture
def base(driver, logged_in_provider):
    return RouteJPage(driver).individual_base(logged_in_provider)


@pytest.mark.parametrize("route", ROUTES, ids=["publication-preview", "publication-details", "publication-publish",
                                               "event-preview", "event-details", "aimodel-details"])
def test_prv_func_310_missing_record_is_reported_not_edited(driver, base, route):
    page = RouteLPage(driver)
    url = f"{base}/{route}"
    text = page.settle(url, *MISSING)
    assert any(m in text.lower() for m in MISSING), f"{url}: a record that does not exist is not reported missing: {text[-500:]!r}"
    assert not page.values_of_inputs(), f"{url}: an editor is offered for a record that does not exist"
