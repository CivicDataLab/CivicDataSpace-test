# tests/api/smoke/test_api_108_resource_schema_format_change.py
#
# updateFileResourceSchema with a column format change either keeps the new
# format or refuses the change. Claiming success while the format reads back
# unchanged is wrong. The column is found by name afterwards, since a format
# change rebuilds the column rows with new ids.
#
# The owner (account 5) builds a draft dataset in its organization with one
# few-row CSV; it is deleted at teardown. Not `readonly`: it writes.

import pytest

from tests.api.aimodel_files import ORG, OWNER, account, data, delete, unique_name, upload

pytestmark = [pytest.mark.api, pytest.mark.smoke]

UPLOAD = "mutation($i: CreateFileResourceInput!){ createFileResources(fileResourceInput:$i){ id } }"
SCHEMA = ("mutation($i: SchemaUpdateInput!){ updateFileResourceSchema(schemaUpdateInput:$i){ "
          "__typename ... on TypeResource { id } ... on OperationInfo { messages { message } } } }")
COLUMNS = "query($r: UUID!){ resourceById(resourceId:$r){ schema { id fieldName format description } } }"


@pytest.fixture(scope="module")
def owner():
    return account(OWNER)


@pytest.fixture(scope="module")
def resource(owner):
    dataset = owner.create_draft("dataset", unique_name(), ORG)
    try:
        body = upload(owner, UPLOAD, {"i": {"dataset": dataset, "files": [None]}}, "variables.i.files.0", f"{unique_name()}.csv")
        yield data(body, "createFileResources", f"dataset {dataset}")[0]["id"]
    finally:
        delete(owner, "dataset", dataset)


def _columns(owner, resource):
    return {c["fieldName"]: c for c in data(owner.gql(COLUMNS, {"r": resource}), "resourceById", f"resource {resource}")["schema"]}


def test_column_format_change_is_kept_or_refused(owner, resource):
    year = _columns(owner, resource)["year"]
    assert year["format"] == "INTEGER", f"column year of resource {resource} should start as INTEGER: {year}"
    body = owner.gql(SCHEMA, {"i": {"resource": resource, "updates": [
        {"id": year["id"], "description": year["description"], "format": "STRING"}]}})
    result = (body.get("data") or {}).get("updateFileResourceSchema") or {}
    if body.get("errors") or result.get("__typename") != "TypeResource":
        assert _columns(owner, resource)["year"]["format"] == "INTEGER", (
            f"updateFileResourceSchema on {resource} was refused but changed column year: {body}")
        return
    stored = _columns(owner, resource).get("year", {}).get("format")
    assert stored == "STRING", (
        f"updateFileResourceSchema on resource {resource} reported success for column year INTEGER -> STRING, "
        f"but it reads back {stored}")
