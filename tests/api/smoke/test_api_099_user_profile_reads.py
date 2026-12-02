# tests/api/smoke/test_api_099_user_profile_reads.py
#
# An individual publisher's public profile shows what they published. userPublishedDatasets,
# userPublishedUseCases and userContributedSectors must agree with the public listings and
# with the counts on their publisher card (getPublishers), and hold no drafts. userById
# answers anonymous callers without the private fields (DataSpaceBackend#341). Anonymous reads.

import pytest

pytestmark = [pytest.mark.api, pytest.mark.smoke]

CARDS = "getPublishers { __typename ... on TypeUser { id publishedDatasetsCount publishedUseCasesCount contributedSectorsCount } }"
LISTINGS = """
  ds: datasets(includePublic: true) { id user { id } sectors { id } }
  uc: publishedUseCases { id user { id } sectors { id } }
"""
PROFILE = """
  datasets{i}: userPublishedDatasets(userId: "{u}") {{ id status }}
  useCases{i}: userPublishedUseCases(userId: "{u}") {{ id status }}
  sectors{i}: userContributedSectors(userId: "{u}") {{ id }}
  user{i}: userById(userId: "{u}") {{ id fullName username email lastLogin }}
"""


def _users(rows):
    return {r["id"]: r for r in rows if r["__typename"] == "TypeUser"}


@pytest.fixture(scope="module")
def snap(anon_graphql_client):
    """Publisher cards, public listings and three user profiles, from one request.

    The three are the users with the most sectors: real publishers, while the test accounts
    publish into one or two sectors, so concurrent test writes rarely touch them.
    """
    # ponytail: one snapshot, no retry; a publish landing mid-request could still disagree.
    cards = _users(anon_graphql_client.query("{ %s }" % CARDS)["getPublishers"])
    picked = sorted(cards, key=lambda u: -cards[u]["contributedSectorsCount"])[:3]
    if not picked:
        pytest.skip("getPublishers lists no individual publishers")
    data = anon_graphql_client.query(
        "{ pubs: %s %s %s }" % (CARDS, LISTINGS, "".join(PROFILE.format(i=i, u=u) for i, u in enumerate(picked)))
    )
    listed = {"datasets": {}, "useCases": {}}
    for kind, rows in (("datasets", data["ds"]), ("useCases", data["uc"])):
        for x in rows:
            listed[kind].setdefault((x["user"] or {}).get("id"), []).append(x)
    return {"data": data, "cards": _users(data["pubs"]), "picked": picked, "listed": listed}


@pytest.mark.readonly
@pytest.mark.parametrize("kind,count", [("datasets", "publishedDatasetsCount"), ("useCases", "publishedUseCasesCount")])
def test_api_099a_profile_lists_what_the_public_listing_shows(snap, kind, count):
    problems = []
    for i, u in enumerate(snap["picked"]):
        shown = snap["data"][f"{kind}{i}"]
        ids = {x["id"] for x in shown}
        listed = {x["id"] for x in snap["listed"][kind].get(u, [])}
        drafts = sorted(x["id"] for x in shown if x["status"] != "PUBLISHED")
        if drafts:
            problems.append(f"user {u} lists unpublished {kind} {drafts}")
        if ids != listed:
            problems.append(f"user {u} profile-only {sorted(ids - listed)}, listing-only {sorted(listed - ids)}")
        if len(shown) != snap["cards"][u][count]:
            problems.append(f"user {u} profile lists {len(shown)}, publisher card says {snap['cards'][u][count]}")
    assert not problems, f"user profile {kind} disagree with the public listings: {problems}"


@pytest.mark.readonly
def test_api_099b_profile_sectors_are_those_of_what_they_published(snap):
    problems = []
    for i, u in enumerate(snap["picked"]):
        shown = {s["id"] for s in snap["data"][f"sectors{i}"]}
        items = snap["listed"]["datasets"].get(u, []) + snap["listed"]["useCases"].get(u, [])
        expected = {s["id"] for x in items for s in x["sectors"]}
        if shown != expected:
            problems.append(f"user {u} misses {sorted(expected - shown)}, shows unpublished-into {sorted(shown - expected)}")
        if len(shown) != snap["cards"][u]["contributedSectorsCount"]:
            problems.append(f"user {u} shows {len(shown)} sectors, publisher card says {snap['cards'][u]['contributedSectorsCount']}")
    assert not problems, f"user profile sectors disagree with what they published: {problems}"


@pytest.mark.readonly
@pytest.mark.deployed_pr("DataSpaceBackend#341")
def test_api_099c_anonymous_user_by_id_hides_private_fields(snap):
    problems = {}
    for i, u in enumerate(snap["picked"]):
        user = snap["data"][f"user{i}"] or {}
        exposed = [f for f in ("email", "lastLogin") if user.get(f)] + (["email-shaped username"] if "@" in (user.get("username") or "") else [])
        if user.get("id") != u or not user.get("fullName") or exposed:
            problems[u] = {"answered id": user.get("id"), "has name": bool(user.get("fullName")), "exposed": exposed}
    assert not problems, f"anonymous userById is wrong for publishers (user id: findings): {problems}"
