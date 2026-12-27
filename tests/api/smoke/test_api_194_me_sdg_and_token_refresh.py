# tests/api/smoke/test_api_194_me_sdg_and_token_refresh.py
#
#   - GraphQL `me` refuses an anonymous caller and, signed in, is the same user as
#     GET /api/auth/user/info/;
#   - GraphQL `sdg(id)` returns the SDG `sdgs` lists under that id, and names an unknown id
#     in its error instead of failing the whole request;
#   - POST /api/auth/token/refresh/ without a refresh token is a 400, and an access token
#     is not accepted as one (bad tokens are test_api_105f).
# Anonymous checks are readonly; the signed-in ones are dev only. Nothing is written.

import pytest
import requests

pytestmark = [pytest.mark.api, pytest.mark.smoke, pytest.mark.regression]

UNKNOWN = "00000000-0000-4000-8000-000000000000"
SDG = "query($id: UUID!) { sdg(id: $id) { id code name number } }"


def _graphql(api_base_url, query, variables=None, token=None):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    resp = requests.post(f"{api_base_url}/api/graphql", json={"query": query, "variables": variables or {}},
                         headers=headers, timeout=60)
    assert resp.status_code == 200, f"GraphQL answered {resp.status_code}: {resp.text[:200]}"
    return resp.json()


@pytest.mark.readonly
def test_api_194a_me_refuses_an_anonymous_caller(api_base_url):
    body = _graphql(api_base_url, "{ me { id email } }")
    assert not body.get("data"), f"anonymous `me` answered user {((body.get('data') or {}).get('me') or {}).get('id')}"
    assert "not authenticated" in str(body.get("errors")).lower(), f"anonymous `me` errors: {body.get('errors')}"


def test_api_194b_me_is_the_user_info_user(api_client, graphql_client):
    me = graphql_client.query("{ me { id email } }")["me"]
    info = api_client.get("/api/auth/user/info/").json()
    assert (str(me["id"]), me["email"]) == (str(info["id"]), info["email"]), f"`me` is user {me['id']}, /auth/user/info/ is user {info['id']}"


@pytest.mark.readonly
def test_api_194c_sdg_by_id_is_the_listed_sdg(anon_graphql_client, api_base_url):
    listed = anon_graphql_client.query("{ sdgs { id code name number } }")["sdgs"]
    if not listed:
        pytest.skip("no SDGs on this backend")
    for sdg in listed:
        body = _graphql(api_base_url, SDG, {"id": sdg["id"]})
        assert body.get("data", {}).get("sdg") == sdg, f"sdg(id: {sdg['id']}) is {body}, `sdgs` lists {sdg}"


@pytest.mark.readonly
def test_api_194d_unknown_sdg_id_is_named_in_the_error(api_base_url):
    body = _graphql(api_base_url, SDG, {"id": UNKNOWN})
    assert body.get("data") == {"sdg": None}, f"sdg(id: {UNKNOWN}) answered {body.get('data')}"
    assert UNKNOWN in str(body.get("errors")), f"sdg(id: {UNKNOWN}) errors do not name the id: {body.get('errors')}"


@pytest.mark.readonly
def test_api_194e_refresh_without_a_token_is_400(anon_api_client):
    resp = anon_api_client.post("/api/auth/token/refresh/", json={})
    assert resp.status_code == 400, f"refresh with no token answered {resp.status_code}"
    assert "access" not in resp.json(), "refresh with no token handed out an access token"


def test_api_194f_access_token_is_not_a_refresh_token(anon_api_client, auth_token):
    resp = anon_api_client.post("/api/auth/token/refresh/", json={"refresh": auth_token})
    assert resp.status_code == 401, f"refresh with an access token answered {resp.status_code}"
    assert "access" not in resp.json(), "refresh with an access token handed out an access token"
