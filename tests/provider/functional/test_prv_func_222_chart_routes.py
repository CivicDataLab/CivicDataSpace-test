# tests/provider/functional/test_prv_func_222_chart_routes.py
#
# Every signed-in chart route, opened by URL as the owner would, as an individual and
# as admin of the account's own organisation: the list, the new-chart page, the
# chart-id entry point, and the build and publish steps of a built chart and of an
# image chart. Each page must show what the API holds for the chart (name, dataset,
# file, type, mapped fields or the uploaded image), not merely load. An account with
# no role in the organisation is refused on a chart edit route. The dataset (with one
# file) and both charts are made through the API with zz-auto names; deleting the
# dataset at teardown removes its charts.

import os
import re
import uuid

import pytest
from selenium.common.exceptions import TimeoutException

from locators.provider.route_k_locators import RouteKLocators as L
from pages.home_page import HomePage
from pages.provider.route_k_page import RouteKPage
from tests.api.publish_ready import PNG_1PX, _upload, add_resource
from utils.provider_api import ProviderAPI

pytestmark = pytest.mark.functional

OUTSIDER = 2
DASHBOARD_PREFIX = re.compile(r"^(.*?/dashboard/[^/?#]+/[^/?#]+)")
EDIT_CHART = ("mutation($i: ResourceChartInput!){ editResourceChart(chartInput:$i){ ... on TypeResourceChart { id } "
              "... on OperationInfo { messages { message } } } }")
UPDATE_IMAGE = ("mutation($i: ResourceChartImageInputPartial!){ updateResourceChartImage(input:$i){ "
                "... on TypeResourceChartImage { id } ... on OperationInfo { messages { message } } } }")
READ_CHART = ("query($c: UUID!){ resourceChart(chartDetailsId:$c){ id name chartType dataset { title } resource { name } "
              "chartOptions { xAxisColumn { fieldName } yAxisColumn { label field { fieldName } } } } }")
READ_IMAGE = "query($i: UUID!){ resourceChartImage(imageId:$i){ id name image { name } dataset { title } } }"


def _charts(api, cleanup, org):
    """A dataset with one file, a Bar chart mapped to its two fields and an image chart; what the API holds for them."""
    stem = f"zz-auto-rc-{uuid.uuid4().hex[:8]}"
    dataset = api.create_draft("dataset", stem, org)
    cleanup.track("dataset", dataset, org)
    add_resource(api.client, dataset)
    resource = api.gql("query($d: UUID!){ getDataset(datasetId:$d){ resources { id schema { id fieldName } } } }",
                       {"d": dataset}, org)["data"]["getDataset"]["resources"][0]
    x, y = (s["id"] for s in resource["schema"])
    chart = api.gql("mutation($r: UUID!){ addResourceChart(resource:$r){ ... on TypeResourceChart { id } } }",
                    {"r": resource["id"]}, org)["data"]["addResourceChart"]["id"]
    options = {"aggregateType": "SUM", "showLegend": False, "orientation": "vertical", "stacked": False,
               "xAxisLabel": "X-Axis", "yAxisLabel": "Y-Axis", "xAxisColumn": x,
               "yAxisColumn": [{"fieldName": y, "label": "b-series", "color": "#123456"}]}
    body = api.gql(EDIT_CHART, {"i": {"chartId": chart, "resource": resource["id"], "name": f"{stem}-bar",
                                      "type": "BAR", "options": options}}, org)
    assert "errors" not in body, f"chart {chart} not configured: {body}"
    image = api.gql("mutation($d: UUID!){ addResourceChartImage(dataset:$d){ ... on TypeResourceChartImage { id } } }",
                    {"d": dataset}, org)["data"]["addResourceChartImage"]["id"]
    body = _upload(api.client, UPDATE_IMAGE, {"i": {"id": image, "dataset": dataset, "name": f"{stem}-image",
                                                    "description": "route test image", "image": None}},
                   "variables.i.image", "chart.png", PNG_1PX)
    assert "errors" not in body, f"image chart {image} not configured: {body}"
    return {
        "stem": stem, "chart": chart, "image": image,
        "built": api.gql(READ_CHART, {"c": chart}, org)["data"]["resourceChart"],
        "pic": api.gql(READ_IMAGE, {"i": image}, org)["data"]["resourceChartImage"],
    }


def _base(driver, logged_in_provider, scope, org):
    if scope == "org":
        logged_in_provider.goto_organizations().select_org(org)
    else:
        logged_in_provider.goto_my_dashboard()
    match = DASHBOARD_PREFIX.match(driver.current_url)
    assert match, f"no dashboard URL after opening the {scope} dashboard: {driver.current_url}"
    return match.group(1)


@pytest.mark.timeout(1200)
@pytest.mark.parametrize("scope", ["individual", "org"])
def test_prv_func_222a_each_chart_route_shows_the_charts_own_data(
    driver, logged_in_provider, provider_api, cleanup, writable_org, scope
):
    """
    Test Case ID: test_prv_func_222a_each_chart_route_shows_the_charts_own_data
    Steps:
      1. API dataset with a file, a mapped Bar chart and an image chart
      2. Open /charts, /charts/new, /charts/<id>, and the build and publish steps of both charts by URL
      3. Each shows the chart's name, dataset, type and mapping (or image) from the API, with no error or login redirect
    """
    org = writable_org if scope == "org" else None
    made = _charts(provider_api, cleanup, org)
    built, pic = made["built"], made["pic"]
    assert built["chartType"] == "BAR" and built["chartOptions"]["xAxisColumn"], f"API does not hold the chart as made: {built}"
    x_name = built["chartOptions"]["xAxisColumn"]["fieldName"]
    y_name = built["chartOptions"]["yAxisColumn"][0]["field"]["fieldName"]
    dataset_title, file_name = built["dataset"]["title"], built["resource"]["name"]
    base = _base(driver, logged_in_provider, scope, writable_org)
    page = RouteKPage(driver)
    charts = f"{base}/charts"
    chart, image = made["chart"], made["image"]

    text = page.open(charts, [built["name"], pic["name"], "Add Chart"])
    assert "Image" in text and "Bar" in text, f"{charts} does not list the chart types: {text[-500:]}"

    page.open(f"{charts}/new", ["Untitled chart", "Build", "Review & Publish", "Dataset *"])

    page.open(f"{charts}/{chart}", [built["name"], "Build"])
    landed = page.wait_for_url_path(f"/{chart}/edit/build")
    assert landed.startswith(charts), f"{charts}/{chart} redirected away from the charts: {landed}"

    page.open(f"{charts}/{image}?type=TypeResourceChartImage", [pic["name"], "Build"])
    page.wait_for_url_path(f"/image/{image}/edit/build")

    page.open(f"{charts}/{chart}/edit/build", [
        built["name"], "Build", "Dataset *", dataset_title, file_name, "Chart Type", "Configure", "X-axis *",
        "Values (Y-axis) *", f"Sum of {y_name}",
    ])
    assert x_name in page.body_text(), f"{charts}/{chart}/edit/build does not show the X-axis field {x_name!r}"

    text = page.open(f"{charts}/{chart}/edit/publish", [
        "Review & Publish", "Dataset & Source", f"DATASET\n{dataset_title}", f"FILE / RESOURCE\n{file_name}",
        "CHART TYPE\nBar", f"X-AXIS\n{x_name}", f"VALUES (Y-AXIS)\n{y_name}", "AGGREGATION\nSum", "Chart name added",
    ])
    assert page.input_value(L.CHART_NAME_INPUT) == built["name"], f"{charts}/{chart}/edit/publish: Chart Name is not {built['name']!r}"

    page.open(f"{charts}/image/{image}/edit/build", [pic["name"], "Build", "Dataset *", dataset_title, "Chart Image", "Remove"])
    assert pic["image"]["name"].split("/")[-1] in page.body_text(), f"{charts}/image/{image}/edit/build does not show the uploaded image {pic['image']['name']!r}"

    page.open(f"{charts}/image/{image}/edit/publish", [
        "Review & Publish", f"DATASET\n{dataset_title}", "CHART TYPE\nUpload Image", "Image uploaded", "Chart name added",
    ])
    assert pic["image"]["name"].split("/")[-1] in page.body_text(), f"{charts}/image/{image}/edit/publish does not show the uploaded image {pic['image']['name']!r}"
    assert page.input_value(L.CHART_NAME_INPUT) == pic["name"], f"{charts}/image/{image}/edit/publish: Chart Name is not {pic['name']!r}"


@pytest.mark.timeout(600)
@pytest.mark.parametrize("route", ["{chart}/edit/build", "image/{image}/edit/build"])
def test_prv_func_222b_outsider_is_refused_on_an_organisations_chart_edit_route(
    driver, base_url, provider_api, cleanup, writable_org, route
):
    """An account with no role in the organisation does not get its draft chart's edit page or data."""
    made = _charts(provider_api, cleanup, writable_org)
    name = made["built"]["name"] if "{chart}" in route else made["pic"]["name"]
    email, password = os.getenv(f"TEST_EMAIL_{OUTSIDER}"), os.getenv(f"TEST_PASSWORD_{OUTSIDER}")
    if not (email and password):
        pytest.skip(f"TEST_EMAIL_{OUTSIDER}/TEST_PASSWORD_{OUTSIDER} not set")
    roles = ProviderAPI(email, password).gql("{ organizations { name } }")["data"]["organizations"]
    assert writable_org not in [o["name"] for o in roles], f"account {OUTSIDER} has a role in {writable_org}; not an outsider"

    driver.delete_all_cookies()
    home = HomePage(driver, base_url)
    home.load()
    home.go_to_login(flow="provider", email=email, password=password, reuse_session=False)
    slug = provider_api.org_slug(writable_org)
    url = f"{base_url.rstrip('/')}/dashboard/organization/{slug}/charts/{route.format(**made)}"
    driver.get(url)
    page = RouteKPage(driver)
    try:  # the owner's page shows the name once its data loads; an outsider's never should
        page.wait_with_timeout(30).until(lambda d: page.failure() or name in page.body_text())
    except TimeoutException:
        pass
    text = page.body_text()
    assert name not in text, f"outsider (account {OUTSIDER}) sees the chart's name on {url}"
    assert made["built"]["dataset"]["title"] not in text, f"outsider (account {OUTSIDER}) sees the chart's dataset on {url}"
