# tests/api/smoke/test_api_133_resource_version_fields.py
#
# Pending: covers open CivicDataLab/DataSpaceBackend#370. Skipped in CI until it merges.
#
# DataSpaceBackend#370 (fixes #362): a resource's `version` and its `versions` history
# were saved (by `createMajorVersion`) but never exposed on `TypeResource`, so no query
# could read back the version a client had just created. The fix adds `version` (a
# string, "v1.0" until the first major version) and `versions` (newest first) to
# `resourceById` / `datasetResources` / `getDataset { resources }`.
#
# This covers only the anonymous, read-only half: a resource's default version and
# empty history. `createMajorVersion` needs an owner token and is left for a
# credentialed follow-up (see PR body).
#
# UNVERIFIED in this run: DataSpaceBackend is Django and wasn't served locally here
# (needs Postgres/Elasticsearch/Redis/Keycloak). Confirmed RED against dev (the fields
# don't exist pre-merge: "Cannot query field 'version' on type 'TypeResource'"). GREEN
# is not run anywhere yet — confirm once #370 is on dev, with this marker still present.

import pytest

pytestmark = [pytest.mark.api, pytest.mark.smoke, pytest.mark.pending_pr("DataSpaceBackend#370")]

DATASETS = "{ datasets(includePublic: true, pagination: {limit: 20}) { id status resources { id } } }"
READ = """query($id: UUID!){ resourceById(resourceId: $id) { id version versions { versionNumber changeDescription createdAt } } }"""


@pytest.fixture(scope="module")
def resource_id(anon_graphql_client):
    for d in anon_graphql_client.query(DATASETS)["datasets"]:
        if d["status"] == "PUBLISHED" and d["resources"]:
            return d["resources"][0]["id"]
    pytest.skip("no published dataset with a resource in the first 20 datasets")


def test_api_133a_version_and_empty_history_are_readable(anon_graphql_client, resource_id):
    data = anon_graphql_client.query(READ, {"id": resource_id})["resourceById"]
    assert data is not None, f"resourceById({resource_id}) returned null"
    assert isinstance(data["version"], str) and data["version"], (
        f"resource {resource_id}: version is {data['version']!r}, expected a non-empty string (#370)")
    assert isinstance(data["versions"], list), (
        f"resource {resource_id}: versions is {data['versions']!r}, expected a list (#370)")
    for v in data["versions"]:
        assert v["versionNumber"] and v["createdAt"], (
            f"resource {resource_id}: a versions entry is missing versionNumber/createdAt: {v}")
