# tests/api/smoke/test_api_098_organization_profile_reads.py
#
# An organization's public profile shows what it published. organizationPublishedDatasets,
# organizationPublishedUseCases (its own and those it partners on) and
# organizationContributedSectors must agree with the public listings and with the counts on
# its publisher card (getPublishers), and hold no drafts. Anonymous reads.
# organizationMembers answers only the organization's own members (DataSpaceBackend#307).

import pytest

pytestmark = [pytest.mark.api, pytest.mark.smoke]

CARDS = "getPublishers { __typename ... on TypeOrganization { id publishedDatasetsCount publishedUseCasesCount contributedSectorsCount membersCount } }"
LISTINGS = """
  ds: datasets(includePublic: true) { id organization { id } sectors { id } }
  uc: publishedUseCases { id organization { id } organizationRelationships { organization { id } } sectors { id } }
"""
PROFILE = """
  datasets{i}: organizationPublishedDatasets(organizationId: "{o}") {{ id status }}
  useCases{i}: organizationPublishedUseCases(organizationId: "{o}") {{ id status }}
  sectors{i}: organizationContributedSectors(organizationId: "{o}") {{ id }}
"""
MEMBERS = 'query($o: ID!){ organizationMembers(organizationId: $o) { id } }'


def _orgs(rows):
    return {r["id"]: r for r in rows if r["__typename"] == "TypeOrganization"}


def _owner(item):
    return (item["organization"] or {}).get("id")


@pytest.fixture(scope="module")
def snap(anon_graphql_client):
    """Publisher cards, public listings and three organization profiles, from one request.

    The three are the organizations with the most sectors: real publishers, while the test
    accounts publish into a single sector, so concurrent test writes rarely touch them.
    """
    # ponytail: one snapshot, no retry; a publish landing mid-request could still disagree.
    cards = _orgs(anon_graphql_client.query("{ %s }" % CARDS)["getPublishers"])
    picked = sorted(cards, key=lambda o: -cards[o]["contributedSectorsCount"])[:3]
    if not picked:
        pytest.skip("getPublishers lists no organizations")
    data = anon_graphql_client.query(
        "{ pubs: %s %s %s }" % (CARDS, LISTINGS, "".join(PROFILE.format(i=i, o=o) for i, o in enumerate(picked)))
    )
    listed = {"datasets": {}, "useCases": {}}
    for d in data["ds"]:
        listed["datasets"].setdefault(_owner(d), []).append(d)
    for u in data["uc"]:
        for o in {_owner(u)} | {r["organization"]["id"] for r in u["organizationRelationships"]}:
            listed["useCases"].setdefault(o, []).append(u)
    return {"data": data, "cards": _orgs(data["pubs"]), "picked": picked, "listed": listed}


@pytest.mark.readonly
@pytest.mark.parametrize("kind,count", [("datasets", "publishedDatasetsCount"), ("useCases", "publishedUseCasesCount")])
def test_api_098a_profile_lists_what_the_public_listing_shows(snap, kind, count):
    problems = []
    for i, o in enumerate(snap["picked"]):
        shown = snap["data"][f"{kind}{i}"]
        ids = {x["id"] for x in shown}
        listed = {x["id"] for x in snap["listed"][kind].get(o, [])}
        drafts = sorted(x["id"] for x in shown if x["status"] != "PUBLISHED")
        if drafts:
            problems.append(f"org {o} lists unpublished {kind} {drafts}")
        if ids != listed:
            problems.append(f"org {o} profile-only {sorted(ids - listed)}, listing-only {sorted(listed - ids)}")
        if len(shown) != snap["cards"][o][count]:
            problems.append(f"org {o} profile lists {len(shown)}, publisher card says {snap['cards'][o][count]}")
    assert not problems, f"organization profile {kind} disagree with the public listings: {problems}"


@pytest.mark.readonly
def test_api_098b_profile_sectors_come_from_what_it_published(snap):
    """Every sector of its published datasets is shown, and nothing it did not publish into."""
    problems = []
    for i, o in enumerate(snap["picked"]):
        shown = {s["id"] for s in snap["data"][f"sectors{i}"]}
        from_datasets = {s["id"] for d in snap["listed"]["datasets"].get(o, []) for s in d["sectors"]}
        from_all = from_datasets | {s["id"] for u in snap["listed"]["useCases"].get(o, []) for s in u["sectors"]}
        if from_datasets - shown or shown - from_all:
            problems.append(f"org {o} misses {sorted(from_datasets - shown)}, shows unpublished-into {sorted(shown - from_all)}")
        if len(shown) != snap["cards"][o]["contributedSectorsCount"]:
            problems.append(f"org {o} shows {len(shown)} sectors, publisher card says {snap['cards'][o]['contributedSectorsCount']}")
    assert not problems, f"organization profile sectors disagree with what it published: {problems}"


def test_api_098c_sector_count_includes_its_own_use_cases(snap):
    """Every card's sector count covers the sectors of all its published datasets and use cases,
    including use cases it owns (not only those it partners on)."""
    wrong = {}
    for o, card in snap["cards"].items():
        items = snap["listed"]["datasets"].get(o, []) + snap["listed"]["useCases"].get(o, [])
        expected = len({s["id"] for x in items for s in x["sectors"]})
        if card["contributedSectorsCount"] != expected:
            wrong[o] = {"shown": card["contributedSectorsCount"], "expected": expected}
    assert not wrong, f"publisher cards count the wrong number of sectors (org id: counts): {wrong}"


@pytest.mark.readonly
@pytest.mark.deployed_pr("DataSpaceBackend#307")
def test_api_098d_anonymous_caller_sees_no_members(snap, anon_graphql_client):
    listed = {o: len(anon_graphql_client.query(MEMBERS, {"o": o})["organizationMembers"]) for o in snap["picked"]}
    leaked = {o: n for o, n in listed.items() if n}
    assert not leaked, f"anonymous organizationMembers lists members (org id: count): {leaked}"


@pytest.mark.deployed_pr("DataSpaceBackend#307")
def test_api_098e_members_see_their_roster_and_outsiders_do_not(snap, graphql_client):
    me = graphql_client.query("{ me { id organizationMemberships { organization { id membersCount } } } }")["me"]
    mine = {m["organization"]["id"]: m["organization"]["membersCount"] for m in me["organizationMemberships"]}
    if not mine:
        pytest.skip(f"user {me['id']} belongs to no organization")
    org, count = next(iter(mine.items()))
    roster = [u["id"] for u in graphql_client.query(MEMBERS, {"o": org})["organizationMembers"]]
    assert me["id"] in roster and len(roster) == count, (
        f"user {me['id']} sees {len(roster)} members of their org {org} (card: {count}), self listed: {me['id'] in roster}")
    outside = next((o for o in snap["cards"] if o not in mine), None)
    if outside:
        seen = graphql_client.query(MEMBERS, {"o": outside})["organizationMembers"]
        assert not seen, f"user {me['id']} sees {len(seen)} members of org {outside}, which they do not belong to"
