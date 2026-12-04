# tests/api/smoke/test_api_119_major_version_reads_back.py
#
# DataSpaceBackend#362: createMajorVersion saved a version no endpoint could read back.
# TypeResource now has version and versions (newest first); the version cut by
# createMajorVersion reads back through resourceById and datasetResources alike.
#
# The owner (account 5) builds a draft dataset with one empty resource; the dataset is
# deleted at teardown. Not `readonly`: it writes.

import pytest

from tests.api.aimodel_files import ORG, OWNER, account, data, delete, unique_name

pytestmark = [pytest.mark.api, pytest.mark.smoke]

UNION = "__typename ... on TypeResource { id } ... on OperationInfo { messages { message } }"
CREATE = "mutation($i: CreateEmptyFileResourceInput!){ createFileResource(fileResourceInput:$i){ %s } }" % UNION
MAJOR = "mutation($i: CreateMajorVersionInput!){ createMajorVersion(input:$i){ %s } }" % UNION
VERSIONS = "version versions { versionNumber changeDescription createdAt }"
BY_ID = "query($r: UUID!){ resourceById(resourceId:$r){ id %s } }" % VERSIONS
LISTED = "query($d: UUID!){ datasetResources(datasetId:$d){ id %s } }" % VERSIONS


@pytest.fixture(scope="module")
def owner():
    return account(OWNER)


@pytest.fixture(scope="module")
def dataset(owner):
    dataset_id = owner.create_draft("dataset", unique_name(), ORG)
    yield dataset_id
    delete(owner, "dataset", dataset_id)


def test_major_versions_read_back_and_agree(owner, dataset):
    created = data(owner.gql(CREATE, {"i": {"dataset": dataset}}), "createFileResource", dataset)
    assert created["__typename"] == "TypeResource", f"createFileResource on {dataset} did not save: {created}"
    resource = created["id"]
    for n, expected in ((1, "v2.0.0"), (2, "v3.0.0")):
        description = f"zz-auto major version {n}"
        saved = data(owner.gql(MAJOR, {"i": {"resourceId": resource, "description": description}}), "createMajorVersion", resource)
        assert saved["__typename"] == "TypeResource", f"createMajorVersion {n} on {resource} did not save: {saved}"
        by_id = data(owner.gql(BY_ID, {"r": resource}), "resourceById", resource)
        listed = {r["id"]: r for r in data(owner.gql(LISTED, {"d": dataset}), "datasetResources", dataset)}
        assert resource in listed, f"resource {resource} is not listed on dataset {dataset}"
        assert by_id["version"] == expected, f"resourceById {resource} after major version {n}: version {by_id['version']}, expected {expected}"
        newest = by_id["versions"][0]
        assert (newest["versionNumber"], newest["changeDescription"]) == (expected, description), (
            f"newest version of {resource} after major version {n}: {newest}, expected {expected} / {description!r}")
        assert newest["createdAt"], f"newest version of {resource} has no createdAt: {newest}"
        assert len(by_id["versions"]) >= n, f"resource {resource} lists {len(by_id['versions'])} versions after {n} major versions"
        assert listed[resource]["version"] == expected and listed[resource]["versions"] == by_id["versions"], (
            f"datasetResources disagrees with resourceById for {resource}: {listed[resource]} vs {by_id}")
    numbers = [v["versionNumber"] for v in by_id["versions"]]
    assert numbers[:2] == ["v3.0.0", "v2.0.0"], f"versions of {resource} are not newest first: {numbers}"
