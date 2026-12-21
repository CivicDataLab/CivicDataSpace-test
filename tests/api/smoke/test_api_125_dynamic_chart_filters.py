# tests/api/smoke/test_api_125_dynamic_chart_filters.py
#
# DataSpaceBackend#387: a chart's filters reach its SQL. The query was built with
# a WHERE clause, then rebuilt from the SELECT list without it, so every filter was
# dropped and the chart drew every row. It also maps the symbols the chart form
# sends ("==", "not in") as well as the word names.
#
# POST /api/generate-dynamic-chart/<resource id>, anonymous, over a published table
# with a text column holding at least two values. POST only, so not run on prod
# (see test_api_106).

import pytest

pytestmark = [pytest.mark.api, pytest.mark.smoke]

DATASETS = ("{ datasets(includePublic: true, pagination: {limit: 100, offset: %d}) "
            "{ id status resources { id schema { fieldName format } } } }")
NUMERIC = {"INTEGER", "NUMBER", "FLOAT", "DECIMAL"}


@pytest.fixture(scope="module")
def table(anon_graphql_client, anon_api_client):
    """(resource id, text column, numeric column, its distinct text values) for a small published table."""
    for offset in range(0, 1000, 100):
        page = anon_graphql_client.query(DATASETS % offset)["datasets"]
        for d in page:
            if d["status"] != "PUBLISHED":
                continue
            for r in d["resources"]:
                schema = r.get("schema") or []
                num = [f["fieldName"] for f in schema if f["format"] in NUMERIC]
                txt = [f["fieldName"] for f in schema if f["format"] == "STRING"]
                if not (num and txt):
                    continue
                resp = anon_api_client.get(f"/api/resources/{r['id']}/data/",
                                           params={"columns": f"{txt[0]},{num[0]}", "limit": 500})
                if resp.status_code != 200 or not 0 < resp.json()["total"] <= 500:
                    continue
                values = sorted({str(row[0]) for row in resp.json()["rows"] if row[0] is not None})
                if len(values) >= 2:
                    return r["id"], txt[0], num[0], values
        if len(page) < 100:
            break
    pytest.skip("no published table with a numeric column and a text column holding two or more values")


def drawn(anon_api_client, table, operator, value):
    """The x-axis categories of a BAR chart filtered on the text column."""
    resource_id, x, y, _ = table
    resp = anon_api_client.post(f"/api/generate-dynamic-chart/{resource_id}", json={
        "chart_type": "BAR", "x_axis_column": x, "aggregate_type": "SUM",
        "y_axis_column": [{"field_name": y, "aggregate_type": "SUM"}],
        "filters": [{"column": x, "operator": operator, "value": value}]})
    assert resp.status_code == 200, (
        f"BAR chart on resource {resource_id} filtered {x} {operator} {value!r} answered "
        f"{resp.status_code}: {resp.text[:200]}")
    return {str(c) for c in resp.json()["xAxis"][0]["data"]}


@pytest.mark.parametrize("operator", ["equals", "=="])
def test_api_125a_equals_filter_draws_only_that_value(anon_api_client, table, operator):
    resource_id, x, _, values = table
    got = drawn(anon_api_client, table, operator, values[0])
    assert got == {values[0]}, (
        f"resource {resource_id}: filter {x} {operator} {values[0]!r} drew {sorted(got)[:10]} "
        f"(of {len(values)} values), not only {values[0]!r}")


@pytest.mark.parametrize("operator", ["not_in", "not in"])
def test_api_125b_not_in_filter_leaves_that_value_out(anon_api_client, table, operator):
    resource_id, x, _, values = table
    got = drawn(anon_api_client, table, operator, values[0])
    assert got == set(values[1:]), (
        f"resource {resource_id}: filter {x} {operator} {values[0]!r} drew {sorted(got)[:10]}, "
        f"expected the other {len(values) - 1} values without it")
