# tests/api/smoke/test_api_122_asset_upload_api.py
#
# DataSpaceBackend#386 added a new upload path for images embedded by URL
# (dataset/AI model/collaborative/use case rich text, use case image blocks):
# requestAssetUpload -> POST to S3 -> confirmAssetUpload, plus deleteAssets to
# remove them. "Any signed-in user can request an upload" (PR body), so an
# anonymous caller must be refused at every step, not just the first.
#
# No test credentials in this environment: this file only exercises the
# anonymous/unauthenticated contract (schema shape + permission refusal),
# which needs no login. The authenticated upload/confirm/delete round trip
# through a real S3 presigned POST is not covered here — see the PR body.

import pytest

pytestmark = [pytest.mark.api, pytest.mark.smoke, pytest.mark.readonly, pytest.mark.deployed_pr("DataSpaceBackend#386")]

ZERO_UUID = "00000000-0000-0000-0000-000000000000"
EXPECTED_ASSET_USAGE = {
    "DATASETS", "USE_CASES", "COLLABORATIVES", "PUBLICATIONS", "AI_MODELS", "EVENTS", "ORGANIZATIONS",
}
REFUSAL = ("authenticat", "permission", "not allowed", "login", "unauthor", "forbidden")

SCHEMA_QUERY = """
{
  assetUsage: __type(name: "AssetUsage") { enumValues { name } }
  mutationType: __type(name: "Mutation") { fields { name } }
}
"""


def test_api_122_asset_upload_mutations_and_enum_in_schema(anon_graphql_client):
    data = anon_graphql_client.query(SCHEMA_QUERY)
    enum_values = {v["name"] for v in (data["assetUsage"] or {}).get("enumValues", [])}
    assert enum_values == EXPECTED_ASSET_USAGE, f"AssetUsage enum values {enum_values} != {EXPECTED_ASSET_USAGE}"

    mutation_names = {f["name"] for f in data["mutationType"]["fields"]}
    for name in ("requestAssetUpload", "confirmAssetUpload", "deleteAssets"):
        assert name in mutation_names, f"{name} is missing from the Mutation type"


@pytest.mark.parametrize("case", ["request", "confirm", "delete"])
def test_api_122_anonymous_caller_is_refused(anon_graphql_client, case):
    if case == "request":
        query = "mutation($c: String!, $u: AssetUsage!){ requestAssetUpload(contentType: $c, usedIn: $u){ success errors { nonFieldErrors } } }"
        variables = {"c": "image/png", "u": "DATASETS"}
        key = "requestAssetUpload"
    elif case == "confirm":
        query = "mutation($a: UUID!){ confirmAssetUpload(assetId: $a){ success errors { nonFieldErrors } } }"
        variables = {"a": ZERO_UUID}
        key = "confirmAssetUpload"
    else:
        query = "mutation($a: [UUID!]!){ deleteAssets(assetIds: $a){ success errors { nonFieldErrors } } }"
        variables = {"a": [ZERO_UUID]}
        key = "deleteAssets"

    data = anon_graphql_client.query(query, variables)
    result = data[key]
    message = " ".join(result.get("errors", {}).get("nonFieldErrors") or []).lower()
    assert result["success"] is False, f"{case}: an anonymous caller was not refused: {result!r}"
    assert any(w in message for w in REFUSAL), f"{case}: refused but not with a permission/auth message: {message[:120]!r}"
