# tests/provider/functional/test_prv_func_237_publications_listing.py
#
# The Publications listing (018 covers the other five kinds; 212 only unpublishes
# from it): tab counts, the Draft tab, search, sort, and Delete with its confirm
# dialog, for the individual account and for its organization. Drafts come from
# the API with a 'zz-auto-' name; the backend is the judge of what Delete did.

import uuid

import pytest

pytestmark = pytest.mark.functional

KIND, SECTION = "publication", "Publications"


@pytest.mark.parametrize("scope", ["individual", "org"])
def test_prv_func_237_publications_tabs_search_sort_delete(scope, open_listing, provider_api, cleanup, request):
    org = request.getfixturevalue("writable_org") if scope == "org" else None
    stem = f"zz-auto-pl-{uuid.uuid4().hex[:8]}"
    first, second = f"{stem}-a", f"{stem}-b"
    for title in (first, second):
        cleanup.track(KIND, provider_api.create_draft(KIND, title, org), org)

    def backend_tabs():
        by = {r["status"]: r["count"] for r in provider_api.listing(KIND, org)["statusCounts"]}
        draft, published = by.get("DRAFT", 0), by.get("PUBLISHED", 0)
        return {"All": draft + published, "Draft": draft, "Published": published}

    table = open_listing(scope, SECTION)
    tabs = table.wait_for_counts(backend_tabs)

    table.select_tab("Draft")
    rows = table.wait_for_rows(
        lambda r: len(r) == min(10, tabs["Draft"]) and all(x["status"] == "Draft" for x in r),
        f"The Draft tab should list {min(10, tabs['Draft'])} draft rows, all Draft")
    assert {first, second} <= {r["title"] for r in rows}, f"The Draft tab does not list our drafts: {rows}"

    table.select_tab("All").search(stem)
    rows = table.wait_for_rows(lambda r: len(r) == 2, f"Searching {stem!r} should leave our two drafts")
    assert {r["title"] for r in rows} == {first, second}
    table.search(f"{stem}-no-such-record")
    assert table.empty_message() == "No records match your filters"

    table.search(stem)
    table.wait_for_rows(lambda r: len(r) == 2, "Search did not narrow the table back to two rows")
    directions = []
    for _ in range(2):
        direction = table.sort_by_name().sort_direction()
        expected = sorted([first, second], reverse=direction == "descending")
        table.wait_for_rows(lambda r: [x["title"] for x in r] == expected, f"Sorted {direction}, the rows should read {expected}")
        directions.append(direction)
    assert sorted(directions) == ["ascending", "descending"], f"Clicking the header twice sorted {directions}"

    table.row_action(first, "Delete")
    dialog = table.dialog_text()
    assert "Delete publication?" in dialog and first in dialog, f"Unexpected confirm dialog: {dialog!r}"
    table.answer_dialog("Cancel")
    assert first in provider_api.names(KIND, org), "Cancel in the confirm dialog still deleted the publication"
    table.row_action(first, "Delete").answer_dialog("Delete")
    assert table.toast_shown("Deleted publication successfully"), "No toast after deleting"
    table.wait_for_rows(lambda r: [x["title"] for x in r] == [second], f"{first!r} is still listed after Delete")
    names = provider_api.names(KIND, org)
    assert first not in names and second in names, "The backend still lists the deleted publication, or lost the other one"

    table.row_action(second, "Edit")
    assert "/publications/edit/" in table.driver.current_url, f"Edit opened {table.driver.current_url}"
