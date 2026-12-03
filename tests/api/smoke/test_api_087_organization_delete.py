# tests/api/smoke/test_api_087_organization_delete.py
#
# DataSpaceBackend#344 (#342): an organization's own admin can delete it; someone who is
# not a member still cannot. Before the fix the role object was compared with the text
# "admin", so every non-superuser was refused. Creates a throwaway organization.

import uuid

import pytest

from tests.api.publications import gql

pytestmark = [pytest.mark.api, pytest.mark.smoke, pytest.mark.deployed_pr("DataSpaceBackend#344")]

CREATE = """
mutation($input: OrganizationInput!) {
  createOrganization(input: $input) {
    ... on TypeOrganization { id }
    ... on OperationInfo { messages { message } }
  }
}
"""
DELETE = "mutation($id: String!){ deleteOrganization(organizationId: $id) }"
MEMBERSHIPS = "{ me { organizationMemberships { role { name } organization { id } } } }"


def _role(client, org_id):
    for m in gql(client, MEMBERSHIPS)["data"]["me"]["organizationMemberships"]:
        if str(m["organization"]["id"]) == str(org_id):
            return m["role"]["name"]
    return None


def test_api_087_admin_deletes_own_organization_and_outsider_cannot(graphql_client_for):
    admin, outsider = graphql_client_for(1), graphql_client_for(2)
    body = gql(admin, CREATE, {"input": {
        "name": f"zz-auto-org-delete-{uuid.uuid4().hex[:8]}",
        "description": "test-sync coverage for DataSpaceBackend#344", "organizationTypes": "NGO",
    }})
    org_id = ((body.get("data") or {}).get("createOrganization") or {}).get("id")
    assert org_id, f"createOrganization failed: {body}"
    assert _role(admin, org_id) == "admin", "the creator is not the new organization's admin"

    refused = gql(outsider, DELETE, {"id": str(org_id)})
    assert refused.get("errors") and not (refused.get("data") or {}).get("deleteOrganization"), (
        f"a non-member was not refused: {refused}")
    assert _role(admin, org_id) == "admin", "the organization went away after the refused delete"

    deleted = gql(admin, DELETE, {"id": str(org_id)})
    assert not deleted.get("errors") and deleted["data"]["deleteOrganization"] is True, (
        f"the organization's admin could not delete it: {deleted.get('errors')}")
    assert _role(admin, org_id) is None, "the organization is still listed after the delete"
