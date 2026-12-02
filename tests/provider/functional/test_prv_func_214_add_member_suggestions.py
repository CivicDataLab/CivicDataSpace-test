# tests/provider/functional/test_prv_func_214_add_member_suggestions.py
#
# DataSpaceFrontend#563: in "Add member", the suggestions must be those for the text in the
# box, not for the text one keystroke earlier. Read-only: the dialog is opened in the
# account's own organization, typed into and closed; nobody is added.

import pytest
from selenium.common.exceptions import TimeoutException

from pages.provider.members_page import MembersPage

pytestmark = pytest.mark.functional

SEARCH = "query($t: String!, $s: String!){ now: searchUsers(searchTerm: $t, limit: 50){ fullName } before: searchUsers(searchTerm: $s, limit: 50){ fullName } }"
NAMES = "{ getPublishers { ... on TypeUser { lastName } } }"


def _names(rows):
    return sorted(r["fullName"] for r in rows)


@pytest.fixture
def term(provider_api):
    """A term matching 1-9 users (the dialog lists 10) whose matches differ from those of the
    term one keystroke shorter, so a list that lags a keystroke shows something else."""
    last_names = {(r.get("lastName") or "")[:3] for r in provider_api.gql(NAMES)["data"]["getPublishers"]}
    for t in sorted(n for n in last_names if len(n) == 3 and n.isalpha())[:5]:
        data = provider_api.gql(SEARCH, {"t": t, "s": t[:-1]})["data"]
        if 0 < len(data["now"]) < 10 and _names(data["now"]) != _names(data["before"]):
            return t, _names(data["now"])
    pytest.skip("no publisher name gives a term whose matches change on its last keystroke")


def test_prv_func_214_suggestions_follow_the_last_keystroke(driver, logged_in_provider, writable_org, term):
    text, expected = term
    logged_in_provider.goto_organizations().select_org(writable_org)
    page = MembersPage(driver).open().open_add_dialog()
    page.type_user_search(text)
    try:
        page.wait_with_timeout(10).until(lambda d: sorted(page.user_suggestions()) == expected)
    except TimeoutException:
        pass
    shown = sorted(page.user_suggestions())
    page.close_dialog()
    assert shown == expected, f"after typing {text!r} the suggestions are {shown}, but searchUsers({text!r}) gives {expected}"
