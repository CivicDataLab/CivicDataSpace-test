# tests/api/smoke/test_api_073_anonymous_mutations.py
#
# Mutations that change the shared taxonomy, metadata fields or dataspaces must refuse
# an anonymous caller. Every attempt aims at the all-zero id, or a label that is
# obviously a probe, so nothing real is touched even if the API lets the call through.
# Hard fail until the advisory GHSA-jcj9-qw6c-98h3 is fixed. DataSpaceBackend#339 moved
# these mutations from no check at all ("anyone") to IsSuperuser; the create/metadata/
# dataspace cases were added once a sweep of #339's diff found they weren't covered here.

import os

import pytest
import requests

pytestmark = [pytest.mark.api, pytest.mark.smoke]

ZERO = "00000000-0000-0000-0000-000000000000"
PROBE = "test-sync-probe-073-will-not-be-created"
ATTEMPTS = {
    "update-sector": ("mutation($i: SectorInputPartial!){ updateSector(input:$i){ __typename } }", {"i": {"id": ZERO}}),
    "delete-sector": ("mutation($i: UUID!){ deleteSector(sectorId:$i) }", {"i": ZERO}),
    "create-sector": ("mutation($i: SectorInput!){ createSector(input:$i){ __typename } }", {"i": {"name": PROBE}}),
    "update-sdg": ("mutation($i: SDGInputPartial!){ updateSdg(input:$i){ __typename } }", {"i": {"id": ZERO}}),
    "delete-sdg": ("mutation($i: UUID!){ deleteSdg(sdgId:$i) }", {"i": ZERO}),
    "create-sdg": ("mutation($i: SDGInput!){ createSdg(input:$i){ __typename } }", {"i": {"name": PROBE, "code": "ZZ"}}),
    "create-metadata": (
        "mutation($i: MetadataInput!){ createMetadata(data:$i){ __typename } }",
        {"i": {"label": PROBE, "dataType": "STRING", "type": "OPTIONAL", "model": "DATASET"}},
    ),
    "update-metadata": ("mutation($i: MetadataInputPartial!){ updateMetadata(data:$i){ __typename } }", {"i": {"id": ZERO}}),
    "create-dataspace": (
        "mutation($i: DataSpaceInput!){ createDataspace(input:$i){ __typename } }",
        {"i": {"name": PROBE, "description": PROBE}},
    ),
    "update-dataspace": ("mutation($i: DataSpaceInputPartial!){ updateDataspace(input:$i){ __typename } }", {"i": {"id": ZERO}}),
    "delete-dataspace": ("mutation($i: DataSpaceInputPartial!){ deleteDataspace(input:$i){ __typename } }", {"i": {"id": ZERO}}),
}
REFUSAL = ("authenticat", "permission", "not allowed", "login", "unauthor", "forbidden")


@pytest.mark.parametrize("case", ATTEMPTS)
def test_api_073_anonymous_caller_is_refused(case):
    base = os.getenv("API_BASE_URL")
    if not base:
        pytest.skip("API_BASE_URL not set")
    query, variables = ATTEMPTS[case]
    body = requests.post(f"{base.rstrip('/')}/api/graphql", json={"query": query, "variables": variables}, timeout=30).json()
    message = " ".join(e.get("message", "") for e in body.get("errors") or []).lower()
    assert any(w in message for w in REFUSAL), f"{case}: an anonymous caller reached the resolver (GHSA-jcj9-qw6c-98h3): {message[:80]!r}"
