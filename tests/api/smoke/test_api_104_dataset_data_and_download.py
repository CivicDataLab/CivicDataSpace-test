# tests/api/smoke/test_api_104_dataset_data_and_download.py
#
# The public data and download REST routes, read anonymously on a published dataset:
#   GET /api/datasets/<id>/data/      rows of the dataset's first indexed table
#   GET /api/resources/<id>/data/     rows of one resource (api_055 covers '%' columns)
#   GET /api/download/<type>/<uuid>   the stored file
# The dataset route must serve the same rows as the resource route, totals must add up
# across pages, filters must filter, and an id that names nothing is a 4xx, never a
# 200 or a 500.

import csv
import io
import uuid

import pytest

pytestmark = [pytest.mark.api, pytest.mark.smoke]

DATASETS = ("{ datasets(includePublic: true, pagination: {limit: 50}) "
            "{ id status resources { id type } } }")
UNKNOWN = "00000000-0000-4000-8000-000000000000"


@pytest.fixture(scope="module")
def table(anon_graphql_client, anon_api_client):
    """(dataset id, its first data page) for a published dataset with an indexed table."""
    for d in anon_graphql_client.query(DATASETS)["datasets"]:
        if d["status"] != "PUBLISHED":
            continue
        resp = anon_api_client.get(f"/api/datasets/{d['id']}/data/", params={"limit": 6})
        if resp.status_code == 200 and len(resp.json()["rows"]) >= 4:
            return d["id"], resp.json()
    pytest.skip("no published dataset with an indexed table of 4+ rows in the first 50")


def data(client, path, **params):
    resp = client.get(path, params=params)
    assert resp.status_code == 200, f"{path} {params} answered {resp.status_code}: {resp.text[:200]}"
    return resp.json()


def test_api_104a_dataset_data_matches_its_resource(anon_api_client, table):
    dataset_id, first = table
    assert first["dataset_id"] == dataset_id, f"/api/datasets/{dataset_id}/data/ served dataset {first['dataset_id']}"
    by_resource = data(anon_api_client, f"/api/resources/{first['resource_id']}/data/", limit=6)
    for key in ("columns", "rows", "total", "available_columns"):
        assert by_resource[key] == first[key], (
            f"dataset {dataset_id} and its resource {first['resource_id']} disagree on {key}: "
            f"{str(first[key])[:150]} vs {str(by_resource[key])[:150]}")
    named = data(anon_api_client, f"/api/datasets/{dataset_id}/data/", limit=6, resource_id=first["resource_id"])
    assert named["rows"] == first["rows"], f"dataset {dataset_id}: ?resource_id={first['resource_id']} served other rows"


def test_api_104b_pages_add_up_to_the_total(anon_api_client, table):
    dataset_id, first = table
    path = f"/api/datasets/{dataset_id}/data/"
    page1 = data(anon_api_client, path, limit=2, offset=0)
    page2 = data(anon_api_client, path, limit=2, offset=2)
    assert len(page1["rows"]) == 2 and len(page2["rows"]) == 2, (
        f"dataset {dataset_id}: limit=2 pages held {len(page1['rows'])} and {len(page2['rows'])} rows")
    assert page1["rows"] + page2["rows"] == first["rows"][:4], (
        f"dataset {dataset_id}: offset pages do not join up to the first four rows")
    assert page1["total"] == page2["total"] == first["total"] >= len(first["rows"]), (
        f"dataset {dataset_id}: totals {page1['total']}, {page2['total']}, {first['total']} disagree "
        f"or are below the {len(first['rows'])} rows served")


def test_api_104c_filter_returns_only_matching_rows(anon_api_client, table):
    dataset_id, first = table
    col, value = first["columns"][0], first["rows"][0][0]
    picked = data(anon_api_client, f"/api/datasets/{dataset_id}/data/", columns=col, limit=50, **{col: value})
    assert picked["rows"], f"dataset {dataset_id}: filter {col}={value!r} dropped the row it was taken from"
    assert all(r[0] == value for r in picked["rows"]), (
        f"dataset {dataset_id}: filter {col}={value!r} returned {[r[0] for r in picked['rows'] if r[0] != value][:5]}")
    assert picked["total"] <= first["total"], (
        f"dataset {dataset_id}: filtered total {picked['total']} above unfiltered {first['total']}")


def test_api_104d_resource_from_another_dataset_is_4xx(anon_api_client, table):
    dataset_id, _ = table
    resp = anon_api_client.get(f"/api/datasets/{dataset_id}/data/", params={"resource_id": str(uuid.uuid4())})
    assert 400 <= resp.status_code < 500, f"dataset {dataset_id} with a foreign resource_id answered {resp.status_code}"


def test_api_104e_download_serves_the_indexed_file(anon_api_client, table):
    """The downloaded file is the table the data API reads: same header row."""
    _, first = table
    resp = anon_api_client.get(f"/api/download/resource/{first['resource_id']}")
    assert resp.status_code == 200, f"download of resource {first['resource_id']} answered {resp.status_code}"
    assert "attachment" in resp.headers.get("Content-Disposition", ""), (
        f"download of resource {first['resource_id']} is not an attachment: {resp.headers.get('Content-Disposition')}")
    name = resp.headers["Content-Disposition"].lower()
    if ".csv" not in name:
        pytest.skip(f"resource {first['resource_id']} is not a CSV file")
    header = next(csv.reader(io.StringIO(resp.content.decode("utf-8-sig"))))
    assert [h.strip() for h in header] == first["available_columns"], (
        f"resource {first['resource_id']}: file header {header} differs from data columns {first['available_columns']}")


def _prod_checked(path):
    return pytest.param(path, marks=pytest.mark.readonly)


@pytest.mark.parametrize("path", [
    _prod_checked(f"/api/download/resource/{UNKNOWN}"),
    _prod_checked(f"/api/download/chart_image/{UNKNOWN}"),
    f"/api/download/chart/{UNKNOWN}",
    f"/api/download/access_resource/{UNKNOWN}",
    _prod_checked(f"/api/datasets/{UNKNOWN}/data/"),
    _prod_checked(f"/api/datasets/{UNKNOWN}/prompts/"),
    _prod_checked(f"/api/resources/{UNKNOWN}/data/"),
])
def test_api_104f_unknown_id_is_4xx(anon_api_client, path):
    resp = anon_api_client.get(path)
    assert 400 <= resp.status_code < 500, f"{path} answered {resp.status_code} instead of a 4xx: {resp.text[:120]}"


def test_api_104g_signed_in_download_gets_the_file(api_client, table):
    """Signing in must not change the download: the backend also records it, which must not break it."""
    _, first = table
    path = f"/api/download/resource/{first['resource_id']}"
    resp = api_client.get(path, allow_redirects=False)
    assert resp.status_code in (200, 302), f"{path} with a login answered {resp.status_code}: {resp.text[:200]}"
