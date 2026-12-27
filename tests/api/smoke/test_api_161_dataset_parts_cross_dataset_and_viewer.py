# tests/api/smoke/test_api_161_dataset_parts_cross_dataset_and_viewer.py
#
# Who may change a dataset's files, charts and chart images, past what api_064
# (outsider and anonymous on someone else's draft) and api_095 (outsider on
# files) cover:
#   - Moving a chart or chart image needs edit rights on BOTH datasets
#     (ChangeChartPermission / ChangeChartImagePermission). The owner may not
#     move its own chart onto a file it cannot edit, pull someone else's chart
#     onto its own file, or build a chart on someone else's file; the same for
#     images and datasets.
#   - An org viewer may see the org's draft but change none of its parts: the
#     edit rule is by role name, a different path from the outsider's.
# Account 4 (admin of test_org_4) owns draft A there; account 2 (no role in
# test_org_4) owns individual draft F; account 5 is a viewer of test_org_4. Each
# draft has one file, one chart and one chart image; both are deleted at
# teardown. Every case reads both drafts back to show nothing moved or changed.
# Not `readonly`: it writes.

import pytest

from tests.api.aimodel_files import account, data, unique_name, upload

pytestmark = [pytest.mark.api, pytest.mark.smoke]

OWNER, FOREIGN, VIEWER = 4, 2, 5
ORG = "test_org_4"
UPLOAD = "mutation($i: CreateFileResourceInput!){ createFileResources(fileResourceInput:$i){ id } }"
VIEW = """query($d: UUID!){ datasetResources(datasetId:$d){ id name }
  chartsDetails(datasetId:$d){ id name status resource { id } }
  datasetResourceCharts(datasetId:$d){ ... on TypeResourceChartImage { id name status } } }"""
EDIT = "mutation($i: ResourceChartInput!){ editResourceChart(chartInput:$i){ __typename } }"
CREATE = "mutation($i: ResourceChartInput!){ createResourceChart(chartInput:$i){ __typename } }"
UPDATE_IMAGE = "mutation($i: ResourceChartImageInputPartial!){ updateResourceChartImage(input:$i){ __typename } }"
MOVED = "zz-auto-moved"

# case -> (caller, mutation, variables from the two drafts' parts)
CASES = {
    "own chart onto a foreign file": (OWNER, EDIT, lambda a, f: {"i": {"chartId": a["chart"], "resource": f["resource"], "name": MOVED}}),
    "foreign chart onto an own file": (OWNER, EDIT, lambda a, f: {"i": {"chartId": f["chart"], "resource": a["resource"], "name": MOVED}}),
    "new chart on a foreign file": (OWNER, CREATE, lambda a, f: {"i": {"resource": f["resource"], "name": MOVED}}),
    "own image into a foreign dataset": (OWNER, UPDATE_IMAGE, lambda a, f: {"i": {"id": a["image"], "dataset": f["dataset"], "name": MOVED}}),
    "foreign image into an own dataset": (OWNER, UPDATE_IMAGE, lambda a, f: {"i": {"id": f["image"], "dataset": a["dataset"], "name": MOVED}}),
    "viewer adds a chart": (VIEWER, "mutation($r: UUID!){ addResourceChart(resource:$r){ __typename } }", lambda a, f: {"r": a["resource"]}),
    "viewer renames a chart": (VIEWER, EDIT, lambda a, f: {"i": {"chartId": a["chart"], "resource": a["resource"], "name": MOVED}}),
    "viewer publishes a chart": (VIEWER, "mutation($c: UUID!){ publishResourceChart(chartId:$c) }", lambda a, f: {"c": a["chart"]}),
    "viewer deletes a chart": (VIEWER, "mutation($c: UUID!){ deleteResourceChart(chartId:$c) }", lambda a, f: {"c": a["chart"]}),
    "viewer adds a chart image": (VIEWER, "mutation($d: UUID!){ addResourceChartImage(dataset:$d){ __typename } }", lambda a, f: {"d": a["dataset"]}),
    "viewer renames a chart image": (VIEWER, UPDATE_IMAGE, lambda a, f: {"i": {"id": a["image"], "dataset": a["dataset"], "name": MOVED}}),
    "viewer deletes a chart image": (VIEWER, "mutation($i: UUID!){ deleteResourceChartImage(resourceChartImageId:$i) }", lambda a, f: {"i": a["image"]}),
    "viewer adds a file": (VIEWER, "mutation($i: CreateEmptyFileResourceInput!){ createFileResource(fileResourceInput:$i){ __typename } }",
                           lambda a, f: {"i": {"dataset": a["dataset"]}}),
    "viewer renames a file": (VIEWER, "mutation($i: UpdateFileResourceInput!){ updateFileResource(fileResourceInput:$i){ __typename } }",
                              lambda a, f: {"i": {"id": a["resource"], "name": MOVED}}),
    "viewer deletes a file": (VIEWER, "mutation($r: UUID!){ deleteFileResource(resourceId:$r) }", lambda a, f: {"r": a["resource"]}),
}

_accounts = {}


def _api(n):
    if n not in _accounts:
        _accounts[n] = account(n)
    return _accounts[n]


def _draft(api, org):
    """A draft with one file, one chart and one chart image: {"dataset", "resource", "chart", "image"}."""
    parts = {"dataset": api.create_draft("dataset", unique_name(), org)}
    body = upload(api, UPLOAD, {"i": {"dataset": parts["dataset"], "files": [None]}}, "variables.i.files.0", f"{unique_name()}.csv")
    parts["resource"] = data(body, "createFileResources", parts["dataset"])[0]["id"]
    parts["chart"] = data(api.gql("mutation($r: UUID!){ addResourceChart(resource:$r){ ... on TypeResourceChart { id } } }",
                                  {"r": parts["resource"]}), "addResourceChart", parts["dataset"])["id"]
    parts["image"] = data(api.gql("mutation($d: UUID!){ addResourceChartImage(dataset:$d){ ... on TypeResourceChartImage { id } } }",
                                  {"d": parts["dataset"]}), "addResourceChartImage", parts["dataset"])["id"]
    return parts


@pytest.fixture(scope="module")
def drafts():
    made = []
    try:
        for n, org in ((OWNER, ORG), (FOREIGN, None)):
            made.append((_api(n), org, _draft(_api(n), org)))
        yield made[0][2], made[1][2]
    finally:
        for api, org, parts in made:
            error = api.delete("dataset", parts["dataset"], org)
            assert not error, error


def _views(a, f):
    """Each draft as its own owner sees it."""
    out = []
    for n, parts in ((OWNER, a), (FOREIGN, f)):
        body = _api(n).gql(VIEW, {"d": parts["dataset"]})
        assert "errors" not in body, body["errors"]
        out.append(body["data"])
    return out


@pytest.mark.parametrize("case", CASES)
def test_api_161_change_needs_edit_rights_on_every_dataset_touched(drafts, case):
    a, f = drafts
    caller, mutation, variables = CASES[case]
    before = _views(a, f)
    body = _api(caller).gql(mutation, variables(a, f))
    messages = " ".join(e["message"] for e in body.get("errors") or [])
    assert "permission" in messages, f"{case} by account {caller} was not refused: {body}"
    assert _views(a, f) == before, f"{case} was refused but changed a draft"



COLUMNS = "query($r: UUID!){ resourceById(resourceId:$r){ schema { id } } }"
MAPPING = "query($c: UUID!){ resourceChart(chartDetailsId:$c){ chartOptions { xAxisColumn { id } } } }"
EDIT_WITH_MESSAGES = EDIT.replace("__typename", "__typename ... on OperationInfo { messages { message } }")


@pytest.fixture
def foreign_column_mapped(drafts):
    """The owner maps its own chart, on its own file, to a column of the foreign file: (response, column, mapping now)."""
    a, f = drafts
    column = data(_api(FOREIGN).gql(COLUMNS, {"r": f["resource"]}), "resourceById", f["resource"])["schema"][0]["id"]
    body = _api(OWNER).gql(EDIT_WITH_MESSAGES, {"i": {"chartId": a["chart"], "resource": a["resource"], "type": "BAR",
                                                      "options": {"xAxisColumn": column}}})
    mapped = data(_api(OWNER).gql(MAPPING, {"c": a["chart"]}), "resourceChart", a["chart"])["chartOptions"]
    return body, column, mapped


def test_api_161b_chart_cannot_map_a_column_of_another_file(foreign_column_mapped):
    body, column, mapped = foreign_column_mapped
    assert body.get("errors") or "messages" in str(body), f"a chart took a column of another dataset's file: {body}"
    assert column not in str(mapped), f"the chart kept a column of another dataset's file: {mapped}"


def test_api_161c_unknown_column_refusal_is_readable(foreign_column_mapped):
    """The refusal says the column does not exist, not an internal error about OperationInfo."""
    body, _, _ = foreign_column_mapped
    assert "does not exist" in str(body), f"the refusal is not readable: {body}"
