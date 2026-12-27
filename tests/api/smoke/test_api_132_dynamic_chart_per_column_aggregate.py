# tests/api/smoke/test_api_132_dynamic_chart_per_column_aggregate.py
#
# DataSpaceBackend#390 (fixes #388): BaseChart._build_sql_query read only the
# top-level aggregate_type, so a per-column override on a y_axis_column entry
# was ignored and every series got the top-level aggregate instead. Each
# column must now use its own aggregate_type when it names one, and otherwise
# fall back to the top-level value. A request that mixes an aggregated column
# with a plain one (no grouping possible) is refused with 400.
#
# POST /api/generate-dynamic-chart/<resource id>, anonymous, over a published
# table with a text column and two numeric columns. POST only, so not run on
# prod (see test_api_106).

import pytest

pytestmark = [pytest.mark.api, pytest.mark.smoke]

DATASETS = ("{ datasets(includePublic: true, pagination: {limit: 100, offset: %d}) "
            "{ id status resources { id schema { fieldName format } } } }")
NUMERIC = {"INTEGER", "NUMBER", "FLOAT", "DECIMAL"}


@pytest.fixture(scope="module")
def table(anon_graphql_client, anon_api_client):
    """(resource id, text column, two numeric columns, all rows of the three) for a
    small published table with at least two numeric columns."""
    for offset in range(0, 1000, 100):
        page = anon_graphql_client.query(DATASETS % offset)["datasets"]
        for d in page:
            if d["status"] != "PUBLISHED":
                continue
            for r in d["resources"]:
                schema = r.get("schema") or []
                num = [f["fieldName"] for f in schema if f["format"] in NUMERIC]
                txt = [f["fieldName"] for f in schema if f["format"] == "STRING"]
                if len(num) < 2 or not txt:
                    continue
                resp = anon_api_client.get(f"/api/resources/{r['id']}/data/",
                                            params={"columns": f"{txt[0]},{num[0]},{num[1]}", "limit": 500})
                if resp.status_code != 200:
                    continue
                body = resp.json()
                if 0 < body["total"] <= 500:
                    return r["id"], txt[0], num[0], num[1], body["rows"]
        if len(page) < 100:
            break
    pytest.skip("no published table with a text column and two numeric columns, at most 500 rows")


def _expected(rows, group_col_values):
    """Per x-category: row count (for COUNT), and the mean of the third column (for AVERAGE)."""
    counts, sums, n = {}, {}, {}
    for x, _, z in group_col_values:
        counts[x] = counts.get(x, 0) + 1
        if z is not None:
            sums[x] = sums.get(x, 0.0) + float(z)
            n[x] = n.get(x, 0) + 1
    averages = {x: sums[x] / n[x] for x in sums}
    return counts, averages


def test_api_132a_per_column_aggregate_overrides_the_top_level_one(anon_api_client, table):
    resource_id, x, y1, y2, rows = table
    counts, averages = _expected(rows, [(str(r[0]), r[1], r[2]) for r in rows])

    resp = anon_api_client.post(f"/api/generate-dynamic-chart/{resource_id}", json={
        "chart_type": "BAR", "x_axis_column": x, "aggregate_type": "AVERAGE",
        "y_axis_column": [{"field_name": y1, "aggregate_type": "COUNT"}, {"field_name": y2}]})
    assert resp.status_code == 200, (
        f"chart on resource {resource_id} answered {resp.status_code}: {resp.text[:200]}")
    options = resp.json()
    categories = [str(c) for c in options["xAxis"][0]["data"]]
    drawn_count = dict(zip(categories, options["series"][0]["data"]))
    drawn_avg = dict(zip(categories, options["series"][1]["data"]))

    drawn_count = {k: float(v["value"] if isinstance(v, dict) else v) for k, v in drawn_count.items() if k in counts}
    drawn_avg = {k: float(v["value"] if isinstance(v, dict) else v) for k, v in drawn_avg.items() if k in averages}

    assert drawn_count == pytest.approx(counts), (
        f"resource {resource_id}: {y1} (aggregate_type=COUNT) drew {drawn_count}, expected row counts {counts}")
    assert drawn_avg == pytest.approx(averages), (
        f"resource {resource_id}: {y2} (no override, top-level AVERAGE) drew {drawn_avg}, expected {averages}")
    assert drawn_count != pytest.approx(drawn_avg) or counts == averages, (
        "COUNT and AVERAGE drew the same series on this data, so this run can't tell a per-column "
        "override from the top-level aggregate_type being applied to both - pick a different table")


def test_api_132b_mixing_an_aggregated_and_a_plain_column_is_refused(anon_api_client, table):
    resource_id, x, y1, y2, _ = table
    resp = anon_api_client.post(f"/api/generate-dynamic-chart/{resource_id}", json={
        "chart_type": "BAR", "x_axis_column": x,
        "y_axis_column": [{"field_name": y1, "aggregate_type": "SUM"}, {"field_name": y2}]})
    assert resp.status_code == 400, (
        f"mixing an aggregated column with a plain one on resource {resource_id} answered "
        f"{resp.status_code}: {resp.text[:200]}, expected 400 (can't group only part of the columns)")
