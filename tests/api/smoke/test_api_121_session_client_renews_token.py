# tests/api/smoke/test_api_121_session_client_renews_token.py
#
# Access tokens live 5 minutes, an xdist API run longer. The session-scoped
# clients used to hold the token they started with, so tests late in a run went
# out anonymous ("User is not authenticated", "You don't have permission to
# create a resource"). Moves the token source's clock past expiry and checks the
# shared client logs in again and is still signed in. Reads only.

import pytest

pytestmark = [pytest.mark.api, pytest.mark.smoke]


def test_session_client_logs_in_again_before_token_expiry(graphql_client, monkeypatch):
    import tests.api.conftest as conftest

    def me():
        return graphql_client.query("{ me { id } }")["me"]

    user = me()
    assert user, "the session client is not signed in"
    before = graphql_client.session.headers["Authorization"]

    real_time = conftest.time.time
    monkeypatch.setattr(conftest.time, "time", lambda: real_time() + 300)
    assert me() == user, "the session client lost its account after the token's lifetime"
    assert graphql_client.session.headers["Authorization"] != before, (
        "the session client kept sending its first token past expiry")
