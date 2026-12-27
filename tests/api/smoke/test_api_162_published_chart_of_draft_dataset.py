# tests/api/smoke/test_api_162_published_chart_of_draft_dataset.py
#
# A chart or chart image marked published is public only while its dataset is
# published too (visible_charts_q / can_view_chart). api_064 hides draft charts
# of a draft dataset and con_func_307 draft charts of a published one; this is
# the remaining pairing: published charts of a draft dataset, e.g. after the
# dataset is unpublished. An outsider (account 2) and an anonymous caller must
# see neither through any chart read; the owner (account 4) seeing both is the
# control. One draft with one file, chart and chart image, deleted at teardown.
# Not `readonly`: it writes.

import json

import pytest

from tests.api.aimodel_files import account, anonymous, data, run, unique_name, upload
from tests.api.smoke.test_api_064_dataset_parts_permissions import READS, UPLOAD

pytestmark = [pytest.mark.api, pytest.mark.smoke]

OWNER, OUTSIDER, ORG = 4, 2, "test_org_4"
CHART_READS = {
    **{name: READS[name] for name in ("chartsDetails", "resourceChart", "datasetResourceCharts", "resourceChartImage", "resourceChartImages")},
    "getChartData": ("query($d: UUID!){ getChartData(datasetId:$d){ ... on TypeResourceChart { id } ... on TypeResourceChartImage { id } } }",
                     "d", "dataset"),
}


def _read(caller, name, parts):
    query, var, part = CHART_READS[name]
    return run(caller, query, {var: parts[part]})


@pytest.fixture(scope="module")
def draft():
    owner = account(OWNER)
    parts = {"dataset": owner.create_draft("dataset", unique_name(), ORG)}
    try:
        body = upload(owner, UPLOAD, {"i": {"dataset": parts["dataset"], "files": [None]}}, "variables.i.files.0", "qa-162.csv")
        parts["resource"] = data(body, "createFileResources", parts["dataset"])[0]["id"]
        parts["chart"] = data(owner.gql("mutation($r: UUID!){ addResourceChart(resource:$r){ ... on TypeResourceChart { id } } }",
                                         {"r": parts["resource"]}), "addResourceChart", parts["dataset"])["id"]
        parts["image"] = data(owner.gql("mutation($d: UUID!){ addResourceChartImage(dataset:$d){ ... on TypeResourceChartImage { id } } }",
                                         {"d": parts["dataset"]}), "addResourceChartImage", parts["dataset"])["id"]
        assert data(owner.gql("mutation($c: UUID!){ publishResourceChart(chartId:$c) }", {"c": parts["chart"]}),
                    "publishResourceChart", parts["chart"])
        assert data(owner.gql("mutation($i: UUID!){ publishResourceChartImage(resourceChartImageId:$i) }", {"i": parts["image"]}),
                    "publishResourceChartImage", parts["image"])
        yield owner, parts
    finally:
        error = owner.delete("dataset", parts["dataset"], ORG)
        assert not error, error


@pytest.fixture(scope="module")
def outsider():
    return account(OUTSIDER)


@pytest.mark.parametrize("name", CHART_READS)
def test_api_162_published_chart_of_a_draft_dataset_stays_private(draft, outsider, name):
    owner, parts = draft
    seen = json.dumps(_read(owner, name, parts).get("data"))
    assert parts["chart"] in seen or parts["image"] in seen, f"{name}: the owner cannot see its own published chart: {seen}"
    for who, caller in (("outsider", outsider), ("anonymous", anonymous())):
        shown = json.dumps(_read(caller, name, parts).get("data"))
        leaked = [part for part in ("chart", "image") if parts[part] in shown]
        assert not leaked, f"{name} shows the published {leaked} of a draft dataset to {who}: {shown}"
