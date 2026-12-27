# tests/api/smoke/test_api_185_profile_links_validated.py
#
# The profile pages (dashboard/.../profile) save web links: GitHub, LinkedIn and Twitter for a
# user and an organisation, and the organisation's homepage. They are URL fields on the backend,
# so text that is not a URL must be refused and leave the saved value alone. The user is account
# 4, the organisation test_org_4 (its admin is account 4, as in api_056). Anything that does get
# saved is written back at once.

import pytest

from tests.api.smoke.test_api_056_org_role_matrix import accounts  # noqa: F401 (fixture)

pytestmark = [pytest.mark.api, pytest.mark.smoke]

ACCOUNT, ORG = 4, "test_org_4"
BAD = "not a url"
USER = "mutation($i: UpdateUserInput!){ updateUser(input: $i){ __typename } }"
ORG_UPDATE = "mutation($i: OrganizationInputPartial!){ updateOrganization(input: $i){ __typename } }"
CASES = [("user", "githubProfile"), ("user", "linkedinProfile"), ("user", "twitterProfile"),
         ("org", "homepage"), ("org", "githubProfile"), ("org", "linkedinProfile"), ("org", "twitterProfile")]


@pytest.mark.parametrize("owner,field", CASES, ids=[f"{o}-{f}" for o, f in CASES])
def test_api_185_link_that_is_not_a_url_is_refused(accounts, owner, field):
    api = accounts[ACCOUNT]
    org = ORG if owner == "org" else None
    before = api.profile(org)
    try:
        if org:
            body = api.gql(ORG_UPDATE, {"i": {"id": before["id"], field: BAD}}, api.org_slug(org))
        else:
            body = api.gql(USER, {"i": {field: BAD}})
        after = api.profile(org)
        assert after[field] == before[field], f"{owner} {field} {BAD!r} was saved (was {before[field]!r}); response {body}"
        assert body.get("errors"), f"{owner} {field} {BAD!r} was not refused: {body}"
    finally:
        if api.profile(org)[field] == BAD:
            api.restore_profile({"id": before["id"], field: before[field]} if org else {field: before[field]}, org)
