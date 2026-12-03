# tests/api/smoke/test_api_080_publication_contributor_schema.py
#
# DataSpaceBackend#333: createPublication/updatePublication take a
# contributorIds field (user ids), and the publication's contributors field
# resolves to actual users (TypeUser: id, fullName, username, profilePicture),
# replacing the old plain-name-only authors list.
#
# Schema-only: this checks the contract shape by introspection, anonymously
# and read-only. It does not create, save or publish anything, so it is
# gated with deployed_pr/readonly the same as test_api_079, and is safe to
# merge before prod has the feature.
#
# The behaviour this enables (saving contributorIds, clearing authors when
# contributorIds is sent, the duplicate-id and invalid-id rules) needs an
# authenticated mutation and is NOT covered here -- see
# test_api_081_publication_contributors_behavior.py.

import pytest

pytestmark = [pytest.mark.api, pytest.mark.readonly, pytest.mark.deployed_pr("DataSpaceBackend#333")]

INTROSPECT = """
{
  createInput: __type(name: "CreatePublicationInput") { inputFields { name } }
  updateInput: __type(name: "UpdatePublicationInput") { inputFields { name } }
  publication: __type(name: "TypePublication") {
    fields {
      name
      type { kind ofType { kind ofType { kind ofType { kind name } } } }
    }
  }
  user: __type(name: "TypeUser") { fields { name } }
}
"""


@pytest.fixture(scope="module")
def schema(anon_graphql_client):
    return anon_graphql_client.query(INTROSPECT)


def _field_names(type_result):
    return {f["name"] for f in type_result["inputFields"]}


@pytest.mark.smoke
def test_create_input_has_contributor_ids(schema):
    assert "contributorIds" in _field_names(schema["createInput"]), schema["createInput"]


@pytest.mark.smoke
def test_update_input_has_contributor_ids(schema):
    assert "contributorIds" in _field_names(schema["updateInput"]), schema["updateInput"]


@pytest.mark.smoke
def test_publication_contributors_field_resolves_to_users(schema):
    fields = {f["name"]: f for f in schema["publication"]["fields"]}
    assert "contributors" in fields, fields.keys()
    t = fields["contributors"]["type"]
    # [TypeUser!]! -- NON_NULL(LIST(NON_NULL(OBJECT TypeUser)))
    inner = t["ofType"]["ofType"]["ofType"]
    assert inner == {"kind": "OBJECT", "name": "TypeUser"}, t


@pytest.mark.smoke
def test_user_type_has_full_name_and_username(schema):
    names = {f["name"] for f in schema["user"]["fields"]}
    assert {"fullName", "username", "profilePicture"} <= names, names
