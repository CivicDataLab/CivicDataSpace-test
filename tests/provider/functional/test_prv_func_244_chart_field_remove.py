# tests/provider/functional/test_prv_func_244_chart_field_remove.py
#
# Remove on a mapped chart field: the wizard's X-axis chip and Y-axis (values) chip on
# the Build step, and the legacy form's Remove on a second Y-axis column
# (/charts?type=visualize&id=). After each Remove the chart is read back through the
# API and must no longer hold the removed field. The dataset, file and chart come from
# the API with 'zz-auto-' names (helpers from 222); deleting the dataset removes them.
# The legacy form's filter Remove is not covered: filters cannot be arranged through
# the API.

import pytest
from selenium.webdriver.common.by import By

from locators.provider.route_k_locators import RouteKLocators as L
from pages.provider.chart_wizard_page import ChartWizardPage
from pages.provider.route_k_page import RouteKPage
from tests.provider.functional.test_prv_func_222_chart_routes import (
    DASHBOARD_PREFIX, EDIT_CHART, READ_CHART, _charts,
)

pytestmark = pytest.mark.functional

READ_FIELDS = ("query($c: UUID!){ resourceChart(chartDetailsId:$c){ resource { id schema { id fieldName } } "
               "chartOptions { xAxisColumn { id fieldName } yAxisColumn { field { id fieldName } } } } }")


def _held(api, chart, org):
    c = api.gql(READ_FIELDS, {"c": chart}, org)["data"]["resourceChart"]["chartOptions"]
    return (c["xAxisColumn"] or {}).get("fieldName"), [y["field"]["fieldName"] for y in c["yAxisColumn"] or []]


def _open_build(driver, logged_in_provider, scope, org, chart, expect):
    if scope == "org":
        logged_in_provider.goto_organizations().select_org(org)
    else:
        logged_in_provider.goto_my_dashboard()
    base = DASHBOARD_PREFIX.match(driver.current_url).group(1)
    RouteKPage(driver).open(f"{base}/charts/{chart}/edit/build", expect)
    return base


@pytest.mark.timeout(900)
@pytest.mark.parametrize("scope", ["individual", "org"])
@pytest.mark.parametrize("which", ["x", "y"])
def test_prv_func_244a_wizard_remove_clears_the_mapped_field(
    scope, which, driver, logged_in_provider, provider_api, cleanup, request
):
    """
    Steps:
      1. API chart: Bar mapped to an X field and one Y field
      2. Build step: press Remove on the X (or the Y) chip, wait for the autosave
      3. The API chart no longer holds that field and still holds the other
    """
    org = request.getfixturevalue("writable_org") if scope == "org" else None
    made = _charts(provider_api, cleanup, org)
    x, ys = _held(provider_api, made["chart"], org)
    assert x and len(ys) == 1, f"API does not hold the mapped chart: {x} {ys}"
    _open_build(driver, logged_in_provider, scope, org, made["chart"], [made["built"]["name"], "X-axis *"])
    page = ChartWizardPage(driver)
    target = x if which == "x" else f"Sum of {ys[0]}"
    page.click_until((By.XPATH, f"//main//button[@aria-label='Remove {target}']"),
                     lambda d: not d.find_elements(By.XPATH, f"//main//button[@aria-label='Remove {target}']"),
                     message=f"Remove {target} did not take the chip away")
    page.wait_until_synced()
    page.wait_with_timeout(30).until(
        lambda d: _held(provider_api, made["chart"], org) == ((None, ys) if which == "x" else (x, [])),
        message=f"After Remove ({which}) the API holds {_held(provider_api, made['chart'], org)}; expected the {which} field gone")
