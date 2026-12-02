# tests/api/aimodel_files.py
#
# Helpers for test_api_094..097: AI model endpoints, versions and providers,
# dataset file resources and dataset permission grants.
#
# The owner (account 5) creates everything in its own organization, named
# zz-auto-<uuid>, and deletes it at teardown. The outsider (account 2) has no
# role in that organization (checked on dev 2026-12-02). Not account 3: api_067
# briefly adds it to this org, and the runs overlap under xdist.

import json
import os
import uuid

import pytest
import requests

from tests.api.client import GraphQLClient, _request_with_retries
from tests.api.publications import gql
from utils.provider_api import ProviderAPI

OWNER, OUTSIDER = 5, 2
ORG = "test_org_5"
CSV = b"state,year,value\nAssam,2024,1\nBihar,2024,2\n"


def unique_name():
    return f"zz-auto-{uuid.uuid4().hex[:10]}"


def account(n):
    email, password = os.getenv(f"TEST_EMAIL_{n}"), os.getenv(f"TEST_PASSWORD_{n}")
    if not (email and password):
        pytest.skip(f"TEST_EMAIL_{n}/TEST_PASSWORD_{n} not set")
    return ProviderAPI(email, password)


def anonymous():
    return GraphQLClient(os.environ["API_BASE_URL"].rstrip("/"))


def run(caller, query, variables=None):
    """The whole response body, for a signed-in ProviderAPI or an anonymous GraphQLClient."""
    if isinstance(caller, ProviderAPI):
        return caller.gql(query, variables)
    return gql(caller, query, variables)


def data(body, name, target):
    assert "errors" not in body, f"{name} on {target}: GraphQL errors {body['errors']}"
    return body["data"][name]


def ok(body, name, target):
    """The data of a {success, errors, data} mutation that must have succeeded."""
    payload = data(body, name, target)
    assert payload["success"], f"{name} on {target} failed: {payload['errors']}"
    return payload["data"]


def upload(api, query, variables, path, filename, content=CSV):
    """Send a GraphQL multipart request with one file at `path` (e.g. "variables.i.file")."""
    resp = _request_with_retries(
        requests.post, f"{os.environ['API_BASE_URL'].rstrip('/')}/api/graphql",
        headers={"Authorization": api.client.session.headers["Authorization"]},
        data={"operations": json.dumps({"query": query, "variables": variables}), "map": json.dumps({"0": [path]})},
        files={"0": (filename, content)},
    )
    assert resp.status_code == 200, f"upload of {filename} failed: HTTP {resp.status_code} {resp.text[:300]}"
    return resp.json()


def delete(api, kind, record_id):
    """Delete one of the owner's records, failing the teardown if it stays."""
    error = api.delete(kind, record_id, ORG)
    assert not error, f"zz-auto {kind} {record_id} was not deleted from dev: {error}"
