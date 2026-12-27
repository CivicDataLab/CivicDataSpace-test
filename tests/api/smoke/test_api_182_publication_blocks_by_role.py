# tests/api/smoke/test_api_182_publication_blocks_by_role.py
#
# The files and videos of an organisation's draft publication (publications/edit/<id>/files)
# can be added, renamed, removed, reordered or replaced only with change rights on it. A
# viewer of the organisation and an account with no role in it are refused every block
# mutation, and the admin reads the blocks back unchanged. Accounts and roles as in api_056.
# The admin's draft is deleted at teardown.

import uuid

import pytest

from tests.api import publications as pub
from tests.api.smoke.test_api_056_org_role_matrix import ROLES, accounts  # noqa: F401 (fixture)

pytestmark = [pytest.mark.api, pytest.mark.smoke]

REFUSED = {None: ["You don't have permission to modify this resource"]}
R = pub.RESULT
BLOCKS = "query($id: UUID!){ getPublication(publicationId:$id){ blocks { id position title youtubeVideoId fileName } } }"
YOUTUBE = ("mutation($id: UUID!, $u: String!){ addPublicationYoutubeBlock(publicationId:$id, youtubeUrl:$u, title:\"zz\"){ %s "
           "data { id } } }" % R)
OPS = {
    "add-youtube": lambda c, p, b: c.gql(YOUTUBE, {"id": p, "u": "https://youtu.be/dQw4w9WgXcQ"}),
    "rename": lambda c, p, b: c.gql("mutation($b: UUID!){ updatePublicationBlock(blockId:$b, title:\"zz-renamed\"){ %s } }" % R,
                                    {"b": b[0]}),
    "remove": lambda c, p, b: c.gql("mutation($b: UUID!){ removePublicationBlock(blockId:$b){ %s } }" % R, {"b": b[0]}),
    "reorder": lambda c, p, b: c.gql("mutation($id: UUID!, $b: [UUID!]!){ reorderPublicationBlocks(publicationId:$id, "
                                     "blockIds:$b){ %s } }" % R, {"id": p, "b": b[::-1]}),
    "add-file": lambda c, p, b: pub.add_file(c.client, p, "zz.pdf", pub.PDF_BYTES),
    "replace-file": lambda c, p, b: pub.upload(c.client, "mutation($b: UUID!, $file: Upload!){ replacePublicationBlockFile("
                                               "blockId:$b, file:$file){ %s } }" % R, {"b": b[0]}, "zz.pdf", pub.PDF_BYTES),
}


def _payload(body):
    if "success" in body:  # pub.add_file / pub.upload already return the payload
        return body
    assert "errors" not in body, f"GraphQL errors {body['errors']}"
    return next(iter(body["data"].values()))


@pytest.mark.parametrize("op", OPS)
@pytest.mark.parametrize("role", ["viewer", "outsider"])
def test_api_182_block_changes_need_change_rights(accounts, role, op):
    slot, org, admin_slot = ROLES[role]
    caller, admin = accounts[slot], accounts[admin_slot]
    pid = admin.create_draft("publication", f"zz-auto-blocks-{uuid.uuid4().hex[:8]}", org)
    try:
        blocks = [_payload(admin.gql(YOUTUBE, {"id": pid, "u": "https://youtu.be/dQw4w9WgXcQ"}))["data"]["id"] for _ in range(2)]
        before = admin.gql(BLOCKS, {"id": pid})["data"]["getPublication"]["blocks"]
        caller.gql("{ me { id } }")  # renews the caller's token before a direct client call
        result = _payload(OPS[op](caller, pid, blocks))
        assert pub.errors_of(result) == REFUSED, f"account {slot} ({role} of {org}) was not refused {op} on publication {pid}: {result}"
        after = admin.gql(BLOCKS, {"id": pid})["data"]["getPublication"]["blocks"]
        assert after == before, f"{op} by account {slot} ({role} of {org}) was refused but changed the blocks: {before} -> {after}"
    finally:
        admin.delete("publication", pid, org)
