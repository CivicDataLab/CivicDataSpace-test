# tests/api/smoke/test_api_121_qe_internal_auth.py
#
# Pending: covers open CivicDataLab/DataSpaceBackend#337 (head
# `c663b98` ... `31996d1`, see PR body for the full head SHA): the query-engine
# data layer, under new internal, service-only routes at /api/internal/qe/*.
#
# Not deployed yet (today these routes 404 on dev). Once merged, every one of
# them must still refuse a caller with no query-engine service token: 401,
# `{"error": {"code": "not_authenticated", ...}}` (api/views/query_engine/base.py,
# InternalQeView: authentication_classes=[QueryEngineServiceAuthentication]).
# This is the one thing worth checking black-box, from outside and without
# credentials: these are internal endpoints with no browsable UI and no public
# API surface, env-gated (QE_PLATFORM_SECTORS / QE_ENABLED_COLLABORATIVES) and
# backed by Elasticsearch + a separate data DB -- none of which this suite can
# stand up. The data layer itself (scope resolution, profiles, analysis
# queries, AI search) is out of reach for an anonymous black-box test; see the
# gap noted in the PR body.
#
# pending_pr, not deployed_pr: this only proves auth is enforced, so a test
# landing before #337 reaches prod carries no risk -- see SKILL.md section 9.

import pytest

pytestmark = [pytest.mark.api, pytest.mark.smoke, pytest.mark.pending_pr("DataSpaceBackend#337")]

_QE_PATHS = [
    "/api/internal/qe/scope/",
    "/api/internal/qe/search/",
    "/api/internal/qe/summaries/pending/",
]


@pytest.mark.parametrize("path", _QE_PATHS)
def test_qe_internal_endpoint_refuses_anonymous_caller(anon_api_client, path):
    resp = anon_api_client.get(path)
    assert resp.status_code == 401, (
        f"GET {path} with no service token returned {resp.status_code} (expected 401): {resp.text[:300]}"
    )
    body = resp.json()
    assert body.get("error", {}).get("code") == "not_authenticated", (
        f"GET {path}: expected error.code == 'not_authenticated', got {body}"
    )
