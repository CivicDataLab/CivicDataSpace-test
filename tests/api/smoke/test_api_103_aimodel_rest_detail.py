# tests/api/smoke/test_api_103_aimodel_rest_detail.py
#
# GET /api/aimodels/<id>/ is the REST detail of an AI model, open to anonymous callers
# for published models. It must describe the same model GraphQL lists, and an id that
# names no model is a 4xx, never a 500. Anonymous reads.

import pytest

pytestmark = [pytest.mark.api, pytest.mark.smoke]

LIST = ("{ aiModels(filters: {status: ACTIVE}, pagination: {limit: 3}) { id name displayName version "
        "status isPublic modelType provider organization { id } tags { value } sectors { name } } }")


def rest_view(m):
    """A GraphQL aiModels row in the REST serializer's field names."""
    return {
        "id": m["id"], "name": m["name"], "display_name": m["displayName"], "version": m["version"],
        "status": m["status"], "is_public": m["isPublic"], "model_type": m["modelType"],
        "provider": m["provider"], "organization": (m["organization"] or {}).get("id"),
        "tags": sorted(t["value"] for t in m["tags"]), "sectors": sorted(s["name"] for s in m["sectors"]),
    }


def rest_fields(body):
    out = {k: body.get(k) for k in ("id", "name", "display_name", "version", "status", "is_public", "model_type", "provider")}
    out["organization"] = (body.get("organization") or {}).get("id")
    out["tags"], out["sectors"] = sorted(body.get("tags") or []), sorted(body.get("sectors") or [])
    return out


@pytest.fixture(scope="module")
def listed(anon_graphql_client):
    rows = anon_graphql_client.query(LIST)["aiModels"]
    if not rows:
        pytest.skip("no active AI model listed on this backend")
    return rows


@pytest.mark.readonly
def test_api_103a_rest_detail_agrees_with_graphql(anon_api_client, listed):
    for m in listed:
        resp = anon_api_client.get(f"/api/aimodels/{m['id']}/")
        assert resp.status_code == 200, f"/api/aimodels/{m['id']}/ answered {resp.status_code}: {resp.text[:200]}"
        assert rest_fields(resp.json()) == rest_view(m), (
            f"AI model {m['id']}: REST detail {rest_fields(resp.json())} differs from GraphQL {rest_view(m)}")


@pytest.mark.parametrize("model_id", [
    pytest.param("2147483646", marks=pytest.mark.readonly),
    "not-a-number",
    "00000000-0000-4000-8000-000000000000",
])
def test_api_103b_unknown_model_id_is_4xx(anon_api_client, model_id):
    resp = anon_api_client.get(f"/api/aimodels/{model_id}/")
    assert 400 <= resp.status_code < 500, (
        f"/api/aimodels/{model_id}/ answered {resp.status_code} instead of a 4xx: {resp.text[:200]}")
