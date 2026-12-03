# tests/provider/functional/test_prv_func_243_chart_listing.py
#
# The Charts listing (018/019 cover the other kinds, 211b the published lifecycle):
# tab counts, the Draft tab, search, sort, Delete with its confirm dialog and Edit,
# for a mapped chart and an image chart, and paging through more than ten charts,
# for the individual account and for its organization. The dataset, its file and
# the charts come from the API with 'zz-auto-' names (helpers from 222); deleting
# the dataset at teardown removes the charts.

import math
import uuid

import pytest

from tests.provider.functional.test_prv_func_222_chart_routes import EDIT_CHART, _charts
from tests.api.publish_ready import add_resource

pytestmark = pytest.mark.functional

SECTION = "Charts"
PAGE_SIZE = 10


def _backend_tabs(api, org):
    by = {r["status"]: r["count"] for r in api.listing("chart", org)["statusCounts"]}
    draft, published = by.get("DRAFT", 0), by.get("PUBLISHED", 0)
    return {"All": draft + published, "Draft": draft, "Published": published}


@pytest.mark.timeout(900)
@pytest.mark.parametrize("scope", ["individual", "org"])
def test_prv_func_243a_charts_tabs_search_sort_delete_edit(scope, open_listing, provider_api, cleanup, request):
    org = request.getfixturevalue("writable_org") if scope == "org" else None
    made = _charts(provider_api, cleanup, org)
    bar, image = made["built"]["name"], made["pic"]["name"]
    stem = made["stem"]

    table = open_listing(scope, SECTION)
    tabs = table.wait_for_counts(lambda: _backend_tabs(provider_api, org))

    table.select_tab("Draft")
    rows = table.wait_for_rows(
        lambda r: len(r) == min(PAGE_SIZE, tabs["Draft"]) and all(x["status"] == "Draft" for x in r),
        f"The Draft tab should list {min(PAGE_SIZE, tabs['Draft'])} draft rows, all Draft")
    assert tabs["Draft"] >= 2 and tabs["Published"] == tabs["All"] - tabs["Draft"], f"Tab counts {tabs} do not add up"

    table.select_tab("All").search(stem)
    rows = table.wait_for_rows(lambda r: len(r) == 2, f"Searching {stem!r} should leave our two charts")
    assert {r["title"] for r in rows} == {bar, image}, f"Search listed {rows}"
    table.search(f"{stem}-no-such-record")
    assert table.empty_message() == "No records match your filters"

    table.search(stem)
    table.wait_for_rows(lambda r: len(r) == 2, "Search did not narrow the table back to two rows")
    directions = []
    for _ in range(2):
        direction = table.sort_by_name().sort_direction()
        expected = sorted([bar, image], reverse=direction == "descending")
        table.wait_for_rows(lambda r: [x["title"] for x in r] == expected, f"Sorted {direction}, the rows should read {expected}")
        directions.append(direction)
    assert sorted(directions) == ["ascending", "descending"], f"Clicking the header twice sorted {directions}"

    table.row_action(image, "Delete")
    dialog = table.dialog_text()
    assert "Delete chart?" in dialog and image in dialog, f"Unexpected confirm dialog: {dialog!r}"
    table.answer_dialog("Cancel")
    assert image in provider_api.names("chart", org), "Cancel in the confirm dialog still deleted the image chart"
    table.row_action(image, "Delete").answer_dialog("Delete")
    assert table.toast_shown("Deleted chart successfully"), "No toast after deleting"
    table.wait_for_rows(lambda r: [x["title"] for x in r] == [bar], f"{image!r} is still listed after Delete")
    names = provider_api.names("chart", org)
    assert image not in names and bar in names, "The backend still lists the deleted image chart, or lost the other chart"

    table.row_action(bar, "Edit")
    assert f"/charts/{made['chart']}/edit/build" in table.driver.current_url, f"Edit opened {table.driver.current_url}"


@pytest.mark.timeout(900)
@pytest.mark.parametrize("scope", ["individual", "org"])
def test_prv_func_243b_charts_listing_pages(scope, open_listing, provider_api, cleanup, request):
    org = request.getfixturevalue("writable_org") if scope == "org" else None
    stem = f"zz-auto-cp-{uuid.uuid4().hex[:8]}"
    dataset = provider_api.create_draft("dataset", stem, org)
    cleanup.track("dataset", dataset, org)
    add_resource(provider_api.client, dataset)
    resource = provider_api.gql("query($d: UUID!){ getDataset(datasetId:$d){ resources { id schema { id } } } }",
                                {"d": dataset}, org)["data"]["getDataset"]["resources"][0]
    x, y = (s["id"] for s in resource["schema"])
    options = {"aggregateType": "SUM", "showLegend": False, "orientation": "vertical", "stacked": False,
               "xAxisLabel": "X-Axis", "yAxisLabel": "Y-Axis", "xAxisColumn": x,
               "yAxisColumn": [{"fieldName": y, "label": "s", "color": "#123456"}]}
    count = PAGE_SIZE + 1
    for i in range(count):
        chart = provider_api.gql("mutation($r: UUID!){ addResourceChart(resource:$r){ ... on TypeResourceChart { id } } }",
                                 {"r": resource["id"]}, org)["data"]["addResourceChart"]["id"]
        body = provider_api.gql(EDIT_CHART, {"i": {"chartId": chart, "resource": resource["id"], "name": f"{stem}-{i:02d}",
                                                   "type": "BAR", "options": options}}, org)
        assert "errors" not in body, f"chart {chart} not configured: {body}"

    table = open_listing(scope, SECTION)
    table.search(stem)
    pages = math.ceil(count / PAGE_SIZE)
    first = table.wait_for_rows(lambda r: len(r) == PAGE_SIZE, f"Searching {stem!r} should fill page 1 with {PAGE_SIZE} charts")
    assert table.page() == (1, pages), f"{count} charts should make {pages} pages, saw {table.page()}"
    assert not table.page_button_enabled("First Page") and not table.page_button_enabled("Previous Page")
    assert table.page_button_enabled("Next Page") and table.page_button_enabled("Last Page")

    table.go_to_page("Last Page")
    rows = table.wait_for_rows(lambda r: len(r) == count - PAGE_SIZE * (pages - 1), "The last page does not list the remainder")
    assert table.page() == (pages, pages)
    assert not {r["title"] for r in rows} & {r["title"] for r in first}, "The last page repeats rows of page 1"
    assert not table.page_button_enabled("Next Page") and not table.page_button_enabled("Last Page")

    table.go_to_page("First Page")
    table.wait_for_rows(lambda r: r == first, "First Page did not return to the first rows")
    table.go_to_page("Next Page")
    assert table.page() == (2, pages)
    table.go_to_page("Previous Page")
    table.wait_for_rows(lambda r: r == first, "Previous Page did not return to the first rows")
