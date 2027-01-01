# tests/api/org_activity.py
#
# The organisation activity log: every name of its GraphQL contract, for
# test_api_func_015 and test_prv_func_325. Organisation admins and superusers
# read it; the backend keeps it off unless ORG_ACTIVITY_LOG_ENABLED is set.
# Accounts: tests/api/review.py.

import pytest

from tests.api import publications as pub

# TODO: fill in both numbers once the pull requests exist; until then every test marked with these skips.
BE_ACTIVITY_PR = "DataSpaceBackend#0"
FE_ACTIVITY_PR = "DataSpaceFrontend#0"
needs_activity_api = pytest.mark.deployed_pr(BE_ACTIVITY_PR)
needs_activity_ui = pytest.mark.deployed_pr(FE_ACTIVITY_PR, site="HOME_URL_DEV")

# review.KINDS name -> the log's itemType
ITEM_TYPES = {
    "dataset": "DATASET", "prompt": "PROMPT_DATASET", "aimodel": "AI_MODEL", "usecase": "USE_CASE",
    "collaborative": "COLLABORATIVE", "publication": "PUBLICATION", "event": "EVENT",
    "chart": "CHART", "chartimage": "CHART_IMAGE",
}
OUTSIDE = "Outside the organisation"  # the name on downloads by anyone who is not a member
TIMEZONE = "Asia/Kolkata"

ROW = "id createdAt memberId memberName action itemType itemId itemName changedFields count"
LIST = ("query($f: OrganizationActivityFilter, $p: OffsetPaginationInput){ "
        "organizationActivity(filters: $f, pagination: $p){ totalCount items { %s } } }" % ROW)
MEMBERS = "{ organizationActivityMembers { id name lastActiveAt actionCount isCurrentMember } }"
CSV = ("query($f: OrganizationActivityFilter){ organizationActivityCsv(filters: $f)"
       "{ filename content rowCount truncated } }")
READS = {"list": LIST, "members": MEMBERS, "csv": CSV}


def read(caller, query, org_slug=None, variables=None):
    """The whole body, for a ProviderAPI or an anonymous GraphQLClient."""
    if hasattr(caller, "gql"):
        return caller.gql(query, variables, org_slug)
    return pub.gql(caller, query, variables, org_slug)


def _data(body, field):
    assert not body.get("errors"), f"{field} failed: {body['errors']}"
    return body["data"][field]


def enabled(api, org_slug):
    return _data(read(api, "{ activityLogEnabled }", org_slug), "activityLogEnabled")


def page(api, org_slug, offset=0, limit=100, **filters):
    """{"totalCount": n, "items": [rows]}; `filters` are OrganizationActivityFilter fields."""
    variables = {"f": filters, "p": {"offset": offset, "limit": limit}}
    return _data(read(api, LIST, org_slug, variables), "organizationActivity")


def rows_of(api, org_slug, kind, record_id, pages=3):
    """One item's rows. Looked up by id: a row keeps the name the item had then."""
    found = []
    for n in range(pages):
        items = page(api, org_slug, offset=n * 100, itemTypes=[ITEM_TYPES[kind]])["items"]
        found += [r for r in items if r["itemId"] == str(record_id)]
        if len(items) < 100:
            break
    return found


def members(api, org_slug):
    return _data(read(api, MEMBERS, org_slug), "organizationActivityMembers")


def export(api, org_slug, **filters):
    return _data(read(api, CSV, org_slug, {"f": filters}), "organizationActivityCsv")
