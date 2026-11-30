# tests/api/smoke/test_api_082_publication_new_field_limits.py
#
# DataSpaceBackend#335: rules added on top of the ones test_api_068 already
# covers (title length, link-is-a-url, date-is-a-date, spaces-only text).
# This file covers only the new ground from the PR's own rule table that
# 068/070 do not touch:
#   - externalSourceLink: only http/https (ftp refused), and capped at 200 chars
#   - description capped at 1000 chars
#   - publicationDate cannot be in the future
#   - contributorIds / authors capped at 50 entries
#
# UNVERIFIED -- fix applied but not re-executed, no credentials in this
# environment (no TEST_EMAIL_1/TEST_PASSWORD_1). Collection was checked (7
# tests collect with no errors).
#
# test_more_than_50_contributor_ids_is_refused is a known, documented
# exception to the above: it is left skipped, not fixed, because it cannot be
# fixed without a reliable source of >=51 real user ids. See the comment
# directly above that test for why.

import datetime
import uuid

import pytest

from tests.api import publications as pub

pytestmark = [pytest.mark.api, pytest.mark.smoke]

LINK_LIMIT = 200
DESCRIPTION_LIMIT = 1000
CONTRIBUTOR_LIMIT = 50


@pytest.fixture
def owner(graphql_client_for):
    return graphql_client_for(1)


@pytest.fixture
def drafts(owner):
    made = []

    def make(**fields):
        data = pub.create(owner, **fields)
        made.append(data["id"])
        return data

    yield make
    for publication_id in made:
        pub.delete(owner, publication_id)


def _saved(owner, publication_id):
    return pub.get(owner, publication_id)["data"]["getPublication"]


def test_ftp_link_is_refused(owner, drafts):
    data = drafts(title=pub.unique_title())
    payload = pub.update(owner, data["id"], externalSourceLink="ftp://example.org/file")
    assert not payload["success"], "an ftp:// link was accepted as an external source link"
    assert "Enter a valid URL." in pub.errors_of(payload).get("external_source_link", []), payload["errors"]


def test_link_may_be_200_characters_and_not_201(owner, drafts):
    data = drafts(title=pub.unique_title())
    base = "https://example.org/"
    keep = base + "a" * (LINK_LIMIT - len(base))
    assert len(keep) == LINK_LIMIT
    assert pub.update(owner, data["id"], externalSourceLink=keep)["success"], "a 200 character link was refused"

    payload = pub.update(owner, data["id"], externalSourceLink=keep + "a")
    assert not payload["success"], "a 201 character link was accepted"
    assert any(str(LINK_LIMIT) in m for ms in pub.errors_of(payload).values() for m in ms), payload["errors"]


def test_description_may_be_1000_characters_and_not_1001(owner, drafts):
    data = drafts(title=pub.unique_title())
    keep = "d" * DESCRIPTION_LIMIT
    assert pub.update(owner, data["id"], description=keep)["success"], "a 1000 character description was refused"

    payload = pub.update(owner, data["id"], description=keep + "d")
    assert not payload["success"], "a 1001 character description was accepted"
    assert any(str(DESCRIPTION_LIMIT) in m for ms in pub.errors_of(payload).values() for m in ms), payload["errors"]


def test_publication_date_cannot_be_in_the_future(owner, drafts):
    data = drafts(title=pub.unique_title())
    tomorrow = (datetime.date.today() + datetime.timedelta(days=2)).isoformat()
    payload = pub.update(owner, data["id"], publicationDate=tomorrow)
    assert not payload["success"], "a publicationDate well in the future was accepted"
    assert pub.errors_of(payload).get("publication_date"), payload["errors"]


def test_publication_date_today_is_accepted(owner, drafts):
    data = drafts(title=pub.unique_title())
    today = datetime.date.today().isoformat()
    assert pub.update(owner, data["id"], publicationDate=today)["success"], "today's date was refused"


# STILL UNVERIFIED, and known to be wrong as written -- documented gap, not a
# fix: the CI run (DataSpaceBackend run 46345172683) showed this test refused
# for the wrong reason: {'fieldErrors': [{'field': 'contributors', 'messages':
# ['One or more contributors do not exist.']}]} instead of a message naming
# the 50-contributor limit. 51 freshly-generated uuid4()s trip the "do these
# ids exist" check before the ">50" check ever runs, so the test never
# exercises the limit it is named for.
#
# Fixing it needs >=51 distinct, real, existing user ids, and there is no way
# to reach that many without authenticated admin access in this environment:
#   - `users(limit, offset)` ("every user on the platform") is superuser-only
#     on the backend (`authorization/schema/query.py`); it returns `[]` for
#     any non-superuser caller, confirmed live against this environment.
#   - `user(id:)` / `user(username:)` look up one known user at a time; there
#     is no bulk/anonymous listing.
#   - `searchUsers(searchTerm:, limit:)` is authenticated (the suite's `owner`
#     fixture qualifies) but is a name/username/email search over whatever
#     real accounts exist, not an enumeration -- whether a dev/staging
#     database actually holds >=50 distinct real user accounts to search for
#     is unknown from here, and assuming it does would make this test
#     flaky/order-dependent rather than a reliable check of the limit.
# Rather than weaken the assertion to accept either error message (which
# would stop testing the limit entirely) or guess at a search term that may
# or may not return 51 users on a given deployment, this is left unresolved
# until there's a reliable, reachable source of >=51 real user ids (e.g. a
# seeded fixture dataset, or admin credentials in CI).
@pytest.mark.skip(
    reason="needs >=50 distinct real user ids; no reachable way to enumerate "
    "that many without authenticated admin access (see comment above)"
)
def test_more_than_50_contributor_ids_is_refused(owner, drafts):
    data = drafts(title=pub.unique_title())
    too_many = [str(uuid.uuid4()) for _ in range(CONTRIBUTOR_LIMIT + 1)]
    payload = pub.update(owner, data["id"], contributorIds=too_many)
    assert not payload["success"], "more than 50 contributors was accepted"
    assert any(str(CONTRIBUTOR_LIMIT) in m for ms in pub.errors_of(payload).values() for m in ms), payload["errors"]
    # Checked before any database lookup, per the PR body: should refuse even
    # though none of these fake ids exist.


def test_more_than_50_author_names_is_refused(owner, drafts):
    data = drafts(title=pub.unique_title())
    too_many = [f"Author {i}" for i in range(CONTRIBUTOR_LIMIT + 1)]
    payload = pub.update(owner, data["id"], authors=too_many)
    assert not payload["success"], "more than 50 author names was accepted"
    assert any(str(CONTRIBUTOR_LIMIT) in m for ms in pub.errors_of(payload).values() for m in ms), payload["errors"]
