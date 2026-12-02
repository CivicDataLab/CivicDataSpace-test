# tests/api/smoke/test_api_106_dynamic_chart.py
#
# POST /api/generate-dynamic-chart/<resource id> draws an unsaved chart over a resource and
# answers its ECharts options. Anonymous callers, published resources. A SUM bar chart must
# hold, per category, the sum the data API gives for the same rows; bad input is a 4xx,
# never a 500. POST only, so not run on prod.

import uuid
from collections import defaultdict

import pytest

pytestmark = [pytest.mark.api, pytest.mark.smoke]

DATASETS = ("{ datasets(includePublic: true, pagination: {limit: 100}) "
            "{ id status resources { id schema { fieldName format } } } }")
NUMERIC = {"INTEGER", "NUMBER", "FLOAT", "DECIMAL"}


def chart_path(resource_id):
    return f"/api/generate-dynamic-chart/{resource_id}"


@pytest.fixture(scope="module")
def table(anon_graphql_client, anon_api_client):
    """(resource id, text column, numeric column, all rows of the two) for a small published table."""
    for d in anon_graphql_client.query(DATASETS)["datasets"]:
        if d["status"] != "PUBLISHED":
            continue
        for r in d["resources"]:
            schema = r.get("schema") or []
            num = [f["fieldName"] for f in schema if f["format"] in NUMERIC]
            txt = [f["fieldName"] for f in schema if f["format"] == "STRING"]
            if not (num and txt):
                continue
            resp = anon_api_client.get(f"/api/resources/{r['id']}/data/", params={"columns": f"{txt[0]},{num[0]}", "limit": 500})
            if resp.status_code == 200 and 0 < resp.json()["total"] <= 500:
                return r["id"], txt[0], num[0], resp.json()["rows"]
    pytest.skip("no published table with a text and a numeric column and at most 500 rows in the first 100 datasets")


def test_api_106a_sum_bar_chart_matches_the_data(anon_api_client, table):
    resource_id, x, y, rows = table
    resp = anon_api_client.post(chart_path(resource_id), json={
        "chart_type": "BAR", "x_axis_column": x, "y_axis_column": [{"field_name": y, "aggregate_type": "SUM"}]})
    assert resp.status_code == 200, f"BAR chart on resource {resource_id} answered {resp.status_code}: {resp.text[:200]}"
    options = resp.json()
    drawn = dict(zip(options["xAxis"][0]["data"], options["series"][0]["data"]))
    expected = defaultdict(float)
    for cat, val in rows:
        if val is not None:
            expected[str(cat)] += float(val)
    drawn = {str(k): float(v["value"] if isinstance(v, dict) else v) for k, v in drawn.items()}
    assert drawn == pytest.approx(dict(expected)), (
        f"resource {resource_id}: SUM({y}) by {x} drawn as {drawn}, data API rows give {dict(expected)}")


@pytest.mark.parametrize("case,body", [
    ("unknown chart type", {"chart_type": "NOT_A_CHART"}),
    ("unknown column", {"chart_type": "BAR", "x_axis_column": "zz_no_such_column"}),
], ids=["unknown-chart-type", "unknown-column"])
def test_api_106b_bad_chart_request_is_4xx(anon_api_client, table, case, body):
    resource_id = table[0]
    resp = anon_api_client.post(chart_path(resource_id), json=body)
    assert 400 <= resp.status_code < 500, f"{case} on resource {resource_id} answered {resp.status_code}: {resp.text[:120]}"


def test_api_106c_unknown_resource_is_4xx(anon_api_client):
    resource_id = str(uuid.uuid4())
    resp = anon_api_client.post(chart_path(resource_id), json={"chart_type": "BAR"})
    assert 400 <= resp.status_code < 500, f"chart on unknown resource {resource_id} answered {resp.status_code}: {resp.text[:120]}"


def test_api_106d_get_is_405(anon_api_client, table):
    resp = anon_api_client.get(chart_path(table[0]))
    assert resp.status_code == 405, f"GET on chart route for resource {table[0]} answered {resp.status_code}"
