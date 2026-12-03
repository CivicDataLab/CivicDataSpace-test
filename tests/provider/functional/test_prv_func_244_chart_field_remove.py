# tests/provider/functional/test_prv_func_244_chart_field_remove.py
#
# Remove on a mapped chart field: the wizard's X-axis chip and Y-axis (values) chip on
# the Build step, and the legacy form's Remove on a second Y-axis column
# (/charts?type=visualize&id=). After each Remove the chart is read back through the
# API and must no longer hold the removed field. The dataset, file and chart come from
# the API with 'zz-auto-' names (helpers from 222); deleting the dataset removes them.
# The legacy form's filter Remove is not covered: filters cannot be arranged through
# the API.

import time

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


@pytest.mark.timeout(900)
@pytest.mark.parametrize("scope", ["individual", "org"])
def test_prv_func_244b_legacy_form_remove_drops_the_second_y_column(
    scope, driver, logged_in_provider, provider_api, cleanup, request
):
    """
    Steps:
      1. API chart: Bar with two Y columns (a second series labelled 'second-series')
      2. Open /charts?type=visualize&id=<chart>, press Remove on the second Y column
      3. The API chart holds one Y column and it is not 'second-series'
    """
    org = request.getfixturevalue("writable_org") if scope == "org" else None
    made = _charts(provider_api, cleanup, org)
    res = provider_api.gql(READ_FIELDS, {"c": made["chart"]}, org)["data"]["resourceChart"]
    x_id = next(f["id"] for f in res["resource"]["schema"] if f["fieldName"] == res["chartOptions"]["xAxisColumn"]["fieldName"])
    y_id = res["chartOptions"]["yAxisColumn"][0]["field"]["id"]
    options = {"aggregateType": "SUM", "showLegend": False, "orientation": "vertical", "stacked": False,
               "xAxisLabel": "X-Axis", "yAxisLabel": "Y-Axis", "xAxisColumn": x_id,
               "yAxisColumn": [{"fieldName": y_id, "label": "first-series", "color": "#123456"},
                               {"fieldName": y_id, "label": "second-series", "color": "#654321"}]}
    body = provider_api.gql(EDIT_CHART, {"i": {"chartId": made["chart"], "resource": res["resource"]["id"],
                                                "name": made["built"]["name"], "type": "BAR", "options": options}}, org)
    assert "errors" not in body, f"second Y column not set: {body}"

    def labels():
        got = provider_api.gql(READ_CHART, {"c": made["chart"]}, org)["data"]["resourceChart"]["chartOptions"]
        return got["yAxisColumn"] if isinstance(got["yAxisColumn"], list) else [got["yAxisColumn"]]

    assert [y["label"] for y in labels()] == ["first-series", "second-series"], f"API does not hold two columns: {labels()}"
    if scope == "org":
        logged_in_provider.goto_organizations().select_org(request.getfixturevalue("writable_org"))
    else:
        logged_in_provider.goto_my_dashboard()
    base = DASHBOARD_PREFIX.match(driver.current_url).group(1)
    url = f"{base}/charts?type=visualize&id={made['chart']}"
    page = RouteKPage(driver)
    page.open(url, ["Y-axis Column", "Add Y-axis Column"])
    second = "//input[@name='yAxisLabel-1']"
    page.wait_with_timeout(30).until(lambda d: d.find_elements(By.XPATH, second),
                                     message=f"{url}: the form does not show the second Y column")
    remove = (By.XPATH, second + "/ancestor::div[contains(@class,'items-end')][1]//button[normalize-space()='Remove']")
    page.click_until(remove, lambda d: not d.find_elements(By.XPATH, second), message=f"{url}: Remove left the second Y column on the form")
    page.wait_with_timeout(30).until(
        lambda d: [y["label"] for y in labels()] == ["first-series"] or time.sleep(2),
        message=f"After Remove on {url} the API holds {labels()}; expected only first-series")
    page.open(url, ["Y-axis Column", "Add Y-axis Column"])
    assert not driver.find_elements(By.XPATH, second), f"{url}: the removed second Y column is back after reloading the form"
