# tests/api/smoke/test_api_193_activity_feeds.py
#
# The signed-in activity feeds (anonymous refusal is test_api_004/105a):
#   - ?limit=N returns the N newest entries, newest first, at most 20 by default;
#   - the feed of a record that does not exist is a 404.
# The feeds are empty unless the caller consents to activity tracking, and every test
# account has it off, so the limit test switches it on for this account through
# /auth/user/consent/ and restore it afterwards (as test_api_124 does). Dev only.

import pytest

pytestmark = [pytest.mark.api, pytest.mark.smoke, pytest.mark.regression,
              pytest.mark.xdist_group("activity-tracking")]

FEEDS = ["/api/activities/user/", "/api/activities/global/"]
UNKNOWN = "00000000-0000-4000-8000-000000000000"
CONSENT = "/auth/user/consent/"


@pytest.fixture
def tracking_on(api_client, account_lock):
    def consent(enabled=None):
        resp = (api_client.get(CONSENT) if enabled is None
                else api_client.session.put(f"{api_client.base_url}{CONSENT}", json={"activity_tracking_enabled": enabled}, timeout=30))
        assert resp.ok, f"{CONSENT} answered {resp.status_code}: {resp.text[:200]}"
        return resp.json()["activity_tracking_enabled"]

    was = consent()
    assert consent(True) is True, "activity tracking did not switch on"
    yield
    assert consent(was) is was, f"activity tracking was not restored to {was}"


def _feed(client, path, **params):
    resp = client.get(path, params=params)
    assert resp.status_code == 200, f"GET {path} {params} answered {resp.status_code}: {resp.text[:200]}"
    return resp.json()


@pytest.mark.parametrize("feed", FEEDS)
def test_api_193a_limit_returns_the_newest_entries(api_client, tracking_on, feed):
    if api_client.get(feed).status_code == 403:
        pytest.skip(f"{feed} is for platform admins; this account is not one")
    capped = _feed(api_client, feed, limit=2)
    full = _feed(api_client, feed)
    if len(full) < 3:
        pytest.skip(f"{feed} has {len(full)} entries, too few to show a limit")
    assert len(full) <= 20, f"{feed} lists {len(full)} entries by default, the default limit is 20"
    stamps = [a["timestamp"] for a in full]
    assert stamps == sorted(stamps, reverse=True), f"{feed} is not newest first: {stamps[:5]}"
    assert len(capped) == 2, f"{feed}?limit=2 lists {len(capped)} entries"
    # Read first, so newer entries can only push it down the full feed, never out of its top 20.
    assert {a["id"] for a in capped} <= {a["id"] for a in full}, (
        f"{feed}?limit=2 lists {[a['id'] for a in capped]}, not among the newest {[a['id'] for a in full]}")


@pytest.mark.parametrize("path", [
    f"/api/activities/dataset/{UNKNOWN}/",
    f"/api/activities/resource/{UNKNOWN}/",
    "/api/activities/usecase/2147483646/",
])
def test_api_193b_feed_of_an_unknown_record_is_404(api_client, path):
    resp = api_client.get(path)
    assert resp.status_code == 404, f"signed-in GET {path} answered {resp.status_code}: {resp.text[:200]}"
