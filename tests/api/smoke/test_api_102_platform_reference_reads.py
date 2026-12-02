# tests/api/smoke/test_api_102_platform_reference_reads.py
#
# Anonymous reads behind the home page and the filters: `stats` (the platform totals),
# `sdg` (one SDG by id) and `dataspaces` / `dataspace` (the dataspace list and one by
# id). Each must agree with the list it summarises, and an unknown id must not answer
# with someone else's record. Read-only.

import pytest

pytestmark = [pytest.mark.api, pytest.mark.smoke, pytest.mark.readonly]

# stats is cached for 10 minutes (api/schema/stats_schema.py), so records other tests
# publish or delete meanwhile can put it a few behind the live listings. Counting
# drafts or every organization would miss by far more.
STATS_SLACK = 10
ZERO_UUID = "00000000-0000-0000-0000-000000000000"


def _raw(client, query):
    resp = client.session.post(client.endpoint, json={"query": query})
    assert resp.status_code == 200, f"{query} -> HTTP {resp.status_code}: {resp.text[:200]}"
    return resp.json()


def test_api_102a_stats_match_the_public_listings(anon_graphql_client):
    d = anon_graphql_client.query("""{
      stats { totalPublishedDatasets totalPublishedUsecases totalPublishers totalOrganizations totalIndividuals totalUsers }
      ds: datasets(includePublic: true) { id organization { id } user { id } }
      uc: publishedUseCases { id }
    }""")
    s = d["stats"]
    assert s["totalPublishers"] == s["totalOrganizations"] + s["totalIndividuals"], (
        f"totalPublishers is not organizations + individuals: {s}")
    live = {
        "totalPublishedDatasets": len(d["ds"]),
        "totalPublishedUsecases": len(d["uc"]),
        "totalOrganizations": len({x["organization"]["id"] for x in d["ds"] if x["organization"]}),
        "totalIndividuals": len({x["user"]["id"] for x in d["ds"] if not x["organization"] and x["user"]}),
    }
    off = {k: (s[k], v) for k, v in live.items() if abs(s[k] - v) > STATS_SLACK}
    assert not off, f"stats disagree with the public listings by more than {STATS_SLACK} (stats, listed): {off}"
    assert s["totalUsers"] >= s["totalIndividuals"], f"fewer users than individual publishers: {s}"


def test_api_102b_sdg_by_id_matches_the_list(anon_graphql_client):
    sdgs = anon_graphql_client.query("{ sdgs { id code name number slug } }")["sdgs"]
    assert sdgs, "no SDGs listed"
    picked = [sdgs[0], sdgs[len(sdgs) // 2], sdgs[-1]]
    aliases = " ".join(f's{i}: sdg(id: "{x["id"]}") {{ id code name number slug }}' for i, x in enumerate(picked))
    got = anon_graphql_client.query("{ " + aliases + " }")
    wrong = {x["id"]: got[f"s{i}"] for i, x in enumerate(picked) if got[f"s{i}"] != x}
    assert not wrong, f"sdg(id) differs from the sdgs list entry: {wrong}"

    body = _raw(anon_graphql_client, f'{{ sdg(id: "{ZERO_UUID}") {{ id }} }}')
    assert not (body.get("data") or {}).get("sdg"), f"sdg(id) answered for an id that does not exist: {body}"


def test_api_102c_dataspace_by_id_matches_the_list(anon_graphql_client):
    spaces = anon_graphql_client.query("{ dataspaces { id name slug datasetCount } }")["dataspaces"]
    if not spaces:
        pytest.skip("no dataspaces on this environment")
    aliases = " ".join(f'd{i}: dataspace(pk: "{x["id"]}") {{ id name slug datasetCount }}' for i, x in enumerate(spaces))
    got = anon_graphql_client.query("{ " + aliases + " }")
    wrong = {x["id"]: got[f"d{i}"] for i, x in enumerate(spaces) if got[f"d{i}"] != x}
    assert not wrong, f"dataspace(pk) differs from the dataspaces list entry: {wrong}"

    unknown = str(max(int(x["id"]) for x in spaces) + 100000)
    body = _raw(anon_graphql_client, f'{{ dataspace(pk: "{unknown}") {{ id }} }}')
    assert not (body.get("data") or {}).get("dataspace"), f"dataspace(pk: {unknown}) answered for an id that does not exist: {body}"
