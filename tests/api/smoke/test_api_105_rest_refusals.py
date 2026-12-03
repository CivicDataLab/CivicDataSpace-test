# tests/api/smoke/test_api_105_rest_refusals.py
#
# REST routes that must refuse some callers:
#   - every signed-in-only route refuses anonymous callers (401/403);
#   - GET/POST/DELETE /api/organizations/<id>/auditors/ answer only the organization's
#     admins: a viewer and an outsider get 403 and change nothing;
#   - GET /api/aimodels/<id>/ shows a draft model to its owner only (404 for everyone else);
#   - POST /auth/keycloak/login/ and /auth/token/refresh/ refuse a missing or bad token.
# Accounts: 1 is admin of test_org_4, 5 its viewer, 2 a member of neither.

import os
import uuid

import pytest

from tests.api.client import APIClient

pytestmark = [pytest.mark.api, pytest.mark.smoke]

UNKNOWN = "00000000-0000-4000-8000-000000000000"
SIGNED_IN_ONLY = [
    f"/api/activities/dataset/{UNKNOWN}/",
    f"/api/activities/resource/{UNKNOWN}/",
    "/api/activities/organization/1/",
    "/api/activities/usecase/1/",
    "/api/organizations/1/auditors/",
    "/api/users/search-by-email/?email=nobody@example.invalid",
    "/auth/user/info/",
    "/auth/user/consent/",
]


def rest_for(graphql_client_for, api_base_url, n):
    client = APIClient(api_base_url)
    client.session.headers["Authorization"] = graphql_client_for(n).session.headers["Authorization"]
    return client


@pytest.fixture(scope="module")
def org4(graphql_client_for):
    orgs = graphql_client_for(1).query("{ userPermissions { organizations { organizationId organizationName roleName } } }")
    found = [o for o in orgs["userPermissions"]["organizations"] if o["organizationName"] == "test_org_4"]
    if not found or found[0]["roleName"] != "admin":
        pytest.skip("account 1 is not admin of test_org_4 on this backend")
    return found[0]["organizationId"]


@pytest.mark.readonly
@pytest.mark.parametrize("path", SIGNED_IN_ONLY)
def test_api_105a_signed_in_routes_refuse_anonymous(anon_api_client, path):
    resp = anon_api_client.get(path)
    assert resp.status_code in (401, 403), f"anonymous GET {path} answered {resp.status_code}"


def test_api_105b_org_admin_reads_its_auditors(graphql_client_for, api_base_url, org4):
    resp = rest_for(graphql_client_for, api_base_url, 1).get(f"/api/organizations/{org4}/auditors/")
    assert resp.status_code == 200, f"admin read of org {org4} auditors answered {resp.status_code}"
    body = resp.json()
    assert (body["organization_id"], body["organization_name"]) == (org4, "test_org_4"), (
        f"auditors of org {org4} answered for org {body['organization_id']}")
    assert body["count"] == len(body["auditors"]), f"org {org4}: count {body['count']} vs {len(body['auditors'])} auditors listed"


MEMBERS = "query($o: ID!){ organizationMembers(organizationId: $o) { id organizationMemberships { organization { id } role { name } } } }"
PERMS = "{ userPermissions { organizations { organizationId roleName } } }"


def test_api_105g_auditor_list_matches_memberships(graphql_client_for, api_base_url):
    """Orgs where account 2 is an auditor and account 1 an admin: REST lists the auditors GraphQL shows, account 2 among them."""
    admin_of = {o["organizationId"] for o in graphql_client_for(1).query(PERMS)["userPermissions"]["organizations"]
                if o["roleName"] == "admin"}
    audited = [o["organizationId"] for o in graphql_client_for(2).query(PERMS)["userPermissions"]["organizations"]
               if o["roleName"] == "auditor" and o["organizationId"] in admin_of]
    if not audited:
        pytest.skip("account 2 audits no organization that account 1 administers")
    me = graphql_client_for(2).query("{ me { id } }")["me"]["id"]
    admin = rest_for(graphql_client_for, api_base_url, 1)
    for org in audited:
        listed = sorted(a["id"] for a in admin.get(f"/api/organizations/{org}/auditors/").json()["auditors"])
        members = graphql_client_for(1).query(MEMBERS, {"o": org})["organizationMembers"]
        expected = sorted(u["id"] for u in members if any(
            m["organization"]["id"] == org and m["role"]["name"] == "auditor" for m in u["organizationMemberships"]))
        assert listed == expected, f"org {org}: REST auditors {listed} vs GraphQL auditor memberships {expected}"
        assert me in listed, f"org {org}: auditor account 2 (user {me}) missing from REST auditors {listed}"


@pytest.mark.parametrize("slot", [5, 2], ids=["viewer", "outsider"])
@pytest.mark.parametrize("method", ["get", "post", "delete"])
def test_api_105c_non_admins_cannot_touch_auditors(graphql_client_for, api_base_url, org4, slot, method):
    """A made-up user id: were the role check missing, nothing real would change."""
    admin = rest_for(graphql_client_for, api_base_url, 1)
    before = admin.get(f"/api/organizations/{org4}/auditors/").json()["auditors"]
    caller = rest_for(graphql_client_for, api_base_url, slot)
    kwargs = {} if method == "get" else {"json": {"user_id": 2147483646}}
    resp = getattr(caller, method)(f"/api/organizations/{org4}/auditors/", **kwargs)
    assert resp.status_code == 403, (
        f"account {slot} {method.upper()} on org {org4} auditors answered {resp.status_code}")
    after = admin.get(f"/api/organizations/{org4}/auditors/").json()["auditors"]
    assert {a["id"] for a in after} == {a["id"] for a in before}, (
        f"org {org4} auditors changed after account {slot}'s refused {method.upper()}")


def test_api_105d_unknown_org_auditors_is_4xx(graphql_client_for, api_base_url):
    resp = rest_for(graphql_client_for, api_base_url, 1).get("/api/organizations/999999/auditors/")
    assert 400 <= resp.status_code < 500, f"auditors of unknown org answered {resp.status_code}"


@pytest.fixture
def draft_model(graphql_client_for):
    from utils.provider_api import ProviderAPI

    if not (os.getenv("TEST_EMAIL_1") and os.getenv("TEST_PASSWORD_1")):
        pytest.skip("TEST_EMAIL_1 / TEST_PASSWORD_1 not set")
    owner = ProviderAPI(os.environ["TEST_EMAIL_1"], os.environ["TEST_PASSWORD_1"])
    title = f"zz-auto-rest-{uuid.uuid4().hex[:8]}"
    model_id = owner.create_draft("aimodel", title)
    yield model_id, title
    assert owner.delete("aimodel", model_id) is None, f"could not delete draft AI model {model_id}"


def test_api_105e_draft_model_detail_only_for_its_owner(graphql_client_for, api_base_url, anon_api_client, draft_model):
    model_id, title = draft_model
    path = f"/api/aimodels/{model_id}/"
    own = rest_for(graphql_client_for, api_base_url, 1).get(path)
    assert own.status_code == 200 and own.json()["display_name"] == title, (
        f"owner read of draft AI model {model_id} answered {own.status_code}")
    for who, client in (("anonymous", anon_api_client), ("account 2", rest_for(graphql_client_for, api_base_url, 2))):
        resp = client.get(path)
        assert resp.status_code == 404, f"{who} read of draft AI model {model_id} answered {resp.status_code}"


@pytest.mark.parametrize("path,body,expected", [
    ("/auth/keycloak/login/", {}, 400),
    ("/auth/keycloak/login/", {"token": "zz-auto-not-a-token"}, 401),
    ("/auth/token/refresh/", {"refresh": "zz-auto-not-a-token"}, 401),
], ids=["login-without-token", "login-with-bad-token", "refresh-with-bad-token"])
def test_api_105f_auth_routes_refuse_bad_tokens(anon_api_client, path, body, expected):
    resp = anon_api_client.post(path, json=body)
    assert resp.status_code == expected, f"POST {path} {sorted(body)} answered {resp.status_code} instead of {expected}"
    assert "access" not in resp.json(), f"POST {path} {sorted(body)} handed out an access token"
