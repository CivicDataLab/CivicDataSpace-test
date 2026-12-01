# tests/api/smoke/test_api_086_user_privacy.py
#
# DataSpaceBackend#341: a user's email and login name are shown only to people who work
# with them. Anonymous publisher listings, REST publisher search and user(id) hide them,
# and the member picker matches an email-shaped login name only as a whole. Read-only;
# runs wherever #341 is deployed.

import pytest

pytestmark = [pytest.mark.api, pytest.mark.smoke, pytest.mark.readonly, pytest.mark.deployed_pr("DataSpaceBackend#341")]


@pytest.fixture(scope="module")
def user_publishers(anon_graphql_client):
    rows = anon_graphql_client.query("{ getPublishers { __typename ... on TypeUser { id username email lastLogin } } }")
    users = [r for r in rows["getPublishers"] if r["__typename"] == "TypeUser"]
    if not users:
        pytest.skip("no user publishers listed")
    return users


def test_api_086a_publishers_hide_user_emails_and_logins(user_publishers):
    exposed = [u["id"] for u in user_publishers if u["email"] or "@" in (u["username"] or "") or u["lastLogin"]]
    assert not exposed, f"anonymous getPublishers shows email, email-shaped username or lastLogin for users {exposed}"


def test_api_086b_rest_publisher_search_hides_emails(anon_api_client):
    resp = anon_api_client.get("/api/search/publisher/?size=100")
    assert resp.status_code == 200, resp.text[:200]
    results = resp.json().get("results") or []
    exposed = [r.get("id") for r in results if r.get("email") or "@" in (r.get("username") or "")]
    assert not exposed, f"/api/search/publisher/ shows email or email-shaped username for {exposed}"


def test_api_086c_anonymous_user_lookup_returns_nothing(anon_graphql_client, user_publishers):
    uid = user_publishers[0]["id"]
    data = anon_graphql_client.query("query($i: ID){ user(id: $i){ id email } }", {"i": uid})
    assert data["user"] is None, f"anonymous user(id: {uid}) still answers: {sorted(data['user'])}"


def test_api_086d_member_picker_matches_email_only_as_a_whole(graphql_client, test_credentials):
    email = test_credentials[0]
    q = "query($t: String!){ searchUsers(searchTerm: $t, limit: 50){ id } }"
    me = graphql_client.query("{ me { id email } }")["me"]
    assert me["email"] == email, "the signed-in user no longer sees their own email"
    partial = graphql_client.query(q, {"t": "@" + email.split("@")[1]})["searchUsers"]
    assert not partial, f"searchUsers matched {len(partial)} users on part of an email address"
    whole = graphql_client.query(q, {"t": email})["searchUsers"]
    assert me["id"] in [u["id"] for u in whole], "searchUsers no longer finds a user by their whole email"
