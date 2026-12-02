# tests/api/smoke/test_api_095_dataset_file_resources.py
#
# A dataset's file resources: createFileResource, updateFileResource,
# deleteFileResource, updateFileResourceSchema, resetFileResourceSchema and
# createMajorVersion.
# What the owner saves reads back through datasetResources / resourceById, and
# someone with no role in the dataset's organization cannot change any of it.
#
# The owner (account 5) builds a draft dataset in its organization with one
# few-row CSV; it is deleted at teardown. Not `readonly`: it writes.

import pytest

from tests.api.aimodel_files import ORG, OUTSIDER, OWNER, account, data, delete, unique_name, upload

pytestmark = [pytest.mark.api, pytest.mark.smoke]

UNION = "__typename ... on TypeResource { id } ... on OperationInfo { messages { message } }"
UPLOAD = "mutation($i: CreateFileResourceInput!){ createFileResources(fileResourceInput:$i){ id } }"
CREATE = "mutation($i: CreateEmptyFileResourceInput!){ createFileResource(fileResourceInput:$i){ %s } }" % UNION
UPDATE = "mutation($i: UpdateFileResourceInput!){ updateFileResource(fileResourceInput:$i){ %s } }" % UNION
DELETE = "mutation($r: UUID!){ deleteFileResource(resourceId:$r) }"
SCHEMA = "mutation($i: SchemaUpdateInput!){ updateFileResourceSchema(schemaUpdateInput:$i){ %s } }" % UNION
RESET = "mutation($r: UUID!){ resetFileResourceSchema(resourceId:$r){ %s } }" % UNION
MAJOR = "mutation($i: CreateMajorVersionInput!){ createMajorVersion(input:$i){ %s } }" % UNION
RESOURCE = ("query($r: UUID!){ resourceById(resourceId:$r){ id name description previewEnabled "
            "fileDetails { file { name } format } schema { id fieldName format description } } }")
VIEW = ("query($d: UUID!, $r: UUID!){ datasetResources(datasetId:$d){ id name } resourceById(resourceId:$r){ "
        "id name description previewEnabled schema { id fieldName format description } } }")
# What the backend reads from CSV's header and rows: the column list in order, with its types.
COLUMNS = {"state": "STRING", "year": "INTEGER", "value": "INTEGER"}


@pytest.fixture(scope="module")
def owner():
    return account(OWNER)


@pytest.fixture(scope="module")
def dataset(owner):
    dataset_id = owner.create_draft("dataset", unique_name(), ORG)
    yield dataset_id
    delete(owner, "dataset", dataset_id)


@pytest.fixture(scope="module")
def resource(owner, dataset):
    body = upload(owner, UPLOAD, {"i": {"dataset": dataset, "files": [None]}}, "variables.i.files.0", f"{unique_name()}.csv")
    return data(body, "createFileResources", f"dataset {dataset}")[0]["id"]


def _saved(body, name, target):
    result = data(body, name, target)
    assert result["__typename"] == "TypeResource", f"{name} on {target} did not save: {result}"
    return result["id"]


def _resource(owner, resource_id):
    return data(owner.gql(RESOURCE, {"r": resource_id}), "resourceById", f"resource {resource_id}")


def _listed(owner, dataset):
    return [r["id"] for r in data(owner.gql("query($d: UUID!){ datasetResources(datasetId:$d){ id } }", {"d": dataset}),
                                  "datasetResources", f"dataset {dataset}")]


def test_create_file_resource_adds_an_empty_resource(owner, dataset):
    created = _saved(owner.gql(CREATE, {"i": {"dataset": dataset}}), "createFileResource", dataset)
    assert created in _listed(owner, dataset), f"resource {created} made by createFileResource is not listed on dataset {dataset}"
    stored = _resource(owner, created)
    assert stored["fileDetails"] is None and stored["schema"] == [], f"new empty resource {created} is not empty: {stored}"


def test_update_file_resource_saves_name_and_description(owner, resource):
    sent = {"name": f"{unique_name()}.csv", "description": "zz-auto description", "previewEnabled": True}
    _saved(owner.gql(UPDATE, {"i": {"id": resource, **sent}}), "updateFileResource", resource)
    stored = _resource(owner, resource)
    wrong = {k: (stored[k], v) for k, v in sent.items() if stored[k] != v}
    assert not wrong, f"updateFileResource on {resource} did not save (stored, sent): {wrong}"


def test_update_file_resource_puts_a_file_in_an_empty_resource(owner, dataset):
    empty = _saved(owner.gql(CREATE, {"i": {"dataset": dataset}}), "createFileResource", dataset)
    filename = f"{unique_name()}.csv"
    body = upload(owner, UPDATE, {"i": {"id": empty, "previewEnabled": False, "file": None}}, "variables.i.file", filename)
    _saved(body, "updateFileResource", empty)
    stored = _resource(owner, empty)
    details = stored["fileDetails"] or {}
    assert filename in (details.get("file") or {}).get("name", "") and details.get("format") == "CSV", (
        f"resource {empty} does not hold the uploaded {filename}: {details}")
    columns = {c["fieldName"]: c["format"] for c in stored["schema"]}
    assert columns == COLUMNS, f"resource {empty} has columns {columns} after the upload, expected {COLUMNS}"


def test_deleted_file_resource_is_gone(owner, dataset, resource):
    doomed = _saved(owner.gql(CREATE, {"i": {"dataset": dataset}}), "createFileResource", dataset)
    assert data(owner.gql(DELETE, {"r": doomed}), "deleteFileResource", f"resource {doomed}") is True, f"deleteFileResource {doomed} did not return true"
    left = _listed(owner, dataset)
    assert doomed not in left, f"resource {doomed} is still listed on dataset {dataset} after deleteFileResource"
    assert resource in left, f"deleting resource {doomed} also removed resource {resource} of dataset {dataset}"


def test_schema_description_update_is_kept(owner, resource):
    before = {c["fieldName"]: c for c in _resource(owner, resource)["schema"]}
    year = before["year"]
    text = f"{unique_name()} year of the reading"
    _saved(owner.gql(SCHEMA, {"i": {"resource": resource, "updates": [
        {"id": year["id"], "description": text, "format": year["format"]}]}}), "updateFileResourceSchema", resource)
    after = {c["fieldName"]: c for c in _resource(owner, resource)["schema"]}
    expected = {**before, "year": {**year, "description": text}}
    wrong = {n: (after.get(n), expected[n]) for n in expected if after.get(n) != expected[n]}
    assert not wrong, f"describing column year of resource {resource} left the schema wrong (stored, expected): {wrong}"


def test_reset_schema_rebuilds_columns_from_the_file(owner, resource):
    before = {c["id"] for c in _resource(owner, resource)["schema"]}
    _saved(owner.gql(RESET, {"r": resource}), "resetFileResourceSchema", resource)
    after = _resource(owner, resource)["schema"]
    columns = {c["fieldName"]: c["format"] for c in after}
    assert columns == COLUMNS, f"resource {resource} has columns {columns} after the reset, expected {COLUMNS}"
    kept = before & {c["id"] for c in after}
    assert not kept, f"resetFileResourceSchema on {resource} did not rebuild the column list: rows {sorted(kept)} survived"


def test_major_version_can_be_cut_twice(owner, resource):
    # The resource's version is not readable through the API (TypeResource has no
    # version field, and the resource's activity feed comes back empty), so this
    # checks what can be seen: each call is saved, and the second one, numbered
    # from the stored first, does not collide with it on (resource, version).
    for n in (1, 2):
        body = owner.gql(MAJOR, {"i": {"resourceId": resource, "description": f"zz-auto major version {n}"}})
        saved = _saved(body, "createMajorVersion", resource)
        assert saved == resource, f"createMajorVersion {n} on resource {resource} answered for resource {saved}"


@pytest.fixture(scope="module")
def outsider():
    return account(OUTSIDER)


WRITES = {
    "createFileResource": (CREATE, lambda d, r: {"i": {"dataset": d}}),
    "updateFileResource": (UPDATE, lambda d, r: {"i": {"id": r, "name": "zz-auto outsider", "previewEnabled": False}}),
    "deleteFileResource": (DELETE, lambda d, r: {"r": r}),
    "updateFileResourceSchema": (SCHEMA, lambda d, r: {"i": {"resource": r, "updates": []}}),
    "resetFileResourceSchema": (RESET, lambda d, r: {"r": r}),
    "createMajorVersion": (MAJOR, lambda d, r: {"i": {"resourceId": r, "description": "zz-auto outsider"}}),
}


@pytest.mark.parametrize("name", WRITES)
def test_outsider_cannot_change_file_resources(owner, outsider, dataset, resource, name):
    mutation, variables = WRITES[name]
    view = lambda: owner.gql(VIEW, {"d": dataset, "r": resource})
    before = view()
    body = outsider.gql(mutation, variables(dataset, resource))
    messages = " ".join(e["message"] for e in body.get("errors") or [])
    assert "permission" in messages, (
        f"{name} by account {OUTSIDER} (no role in {ORG}) on dataset {dataset} / resource {resource} was not refused: {body}")
    after = view()
    assert after == before, f"{name} by an outsider was refused but changed dataset {dataset}: {before} -> {after}"
