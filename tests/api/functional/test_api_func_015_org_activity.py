# tests/api/functional/test_api_func_015_org_activity.py
#
# The organisation activity log: what is recorded for every kind of item, who may
# read it, the filters and paging, downloads, and the CSV export. test_org_5 is
# shared with other workers, so nothing here counts the whole organisation's
# rows: every assertion is about records the test itself made and removed.
# Member add / role change / removal are not driven here (test_api_067 changes
# these memberships at the same time). Not `readonly`: it writes.

import csv
import io
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from tests.api import org_activity as log
from tests.api import review
from tests.api.aimodel_files import account
from tests.api.collaborative_links import user_id
from tests.api.review import (ADMIN, EDITOR, ORG, OUTSIDER, VIEWER_ORG, assert_refused, ok,  # noqa: F401
                              parents, team_fixture)

pytestmark = [pytest.mark.api, pytest.mark.functional, log.needs_activity_api]


@pytest.fixture(scope="module")
def ctx(team):
    """The team, ORG's slug and the members' ids; skips when this backend has the log switched off."""
    admin, editor = team["admin"], team["editor"]
    slug = admin.org_slug(ORG)
    if log.enabled(admin, slug) is False:
        pytest.skip("the activity log is off on this backend (ORG_ACTIVITY_LOG_ENABLED)")
    return {**team, "slug": slug, "ids": {"admin": str(user_id(admin)), "editor": str(user_id(editor))}}


# ─── What is recorded ────────────────────────────────────────────────────────

@pytest.mark.parametrize("kind", list(review.KINDS))
def test_api_func_015_lifecycle_is_recorded(ctx, parents, kind):
    editor, admin, slug, ids = ctx["editor"], ctx["admin"], ctx["slug"], ctx["ids"]
    new = review.title()
    with review.record(editor, admin, kind, ORG, parents(admin, ORG, kind)) as item:
        what = f"{kind} {item.id}"
        ok(review.edit(editor, item, new), f"renaming {what}")
        pending = ok(review.submit(editor, item), f"submitting {what}")
        ok(review.approve(admin, pending["id"], ORG), f"approving {what}")
        ok(review.publish(admin, item, on=False), f"unpublishing {what}")
        ok(review.publish(admin, item), f"publishing {what}")

    rows = log.rows_of(admin, slug, kind, item.id)  # after the block: it has deleted the item
    done = {(r["action"], r["memberId"]) for r in rows}
    wanted = {(a, ids["editor"]) for a in ("CREATE", "EDIT", "SUBMIT")}
    wanted |= {(a, ids["admin"]) for a in ("APPROVE", "UNPUBLISH", "PUBLISH", "DELETE")}
    assert wanted <= done, f"{what}: missing {sorted(wanted - done)}; recorded {sorted(done)}"
    assert all(r["itemType"] == log.ITEM_TYPES[kind] and r["memberName"] and "@" not in r["memberName"]
               for r in rows), f"{what}: {rows}"
    for action in ("SUBMIT", "DELETE"):
        names = [r["itemName"] for r in rows if r["action"] == action]
        assert names == [new], f"{what}: the {action} row names {names}, not {new!r}"


# ─── Who may read it ─────────────────────────────────────────────────────────

@pytest.mark.parametrize("name", list(log.READS))
def test_api_func_015_refusals(ctx, anon_graphql_client, name):
    query, slug = log.READS[name], ctx["slug"]
    viewer_slug = ctx["admin"].org_slug(VIEWER_ORG)
    # The same documents go through for an admin, so a refusal below is not a broken query.
    ok(log.read(ctx["admin"], query, slug), f"admin reading {name}")
    ok(log.read(ctx["editor"], query, viewer_slug), f"{VIEWER_ORG}'s admin reading {name}")
    ok(log.read(ctx["outsider"], query, ctx["outsider"].org_slug(ctx["outsider_org"])), f"own-org admin reading {name}")
    for who, caller, org in (("an editor", ctx["editor"], slug),
                             ("a viewer", ctx["viewer"], viewer_slug),
                             ("another organisation's admin with a forged header", ctx["outsider"], slug),
                             ("an anonymous caller", anon_graphql_client, slug),
                             ("an admin with no organisation header", ctx["admin"], None)):
        body = log.read(caller, query, org)
        assert_refused(body, f"{who} reading {name}", top_level=True)
        assert not any((body.get("data") or {}).values()), f"{who} was refused {name} but given data: {body}"


def test_api_func_015_unknown_timezone_is_refused(ctx):
    for query in (log.LIST, log.CSV):
        body = log.read(ctx["admin"], query, ctx["slug"], {"f": {"timezone": "Nowhere/City"}})
        assert_refused(body, "an unknown timezone", permission=False, top_level=True)


def test_api_func_015_another_organisation_sees_none_of_it(ctx):
    with review.record(ctx["editor"], ctx["admin"], "event", ORG, complete=False) as item:
        title = review.state(ctx["admin"], item)[1]
        own = ctx["outsider"].org_slug(ctx["outsider_org"])
        assert log.page(ctx["admin"], ctx["slug"], search=title)["totalCount"] > 0
        for filters in ({"search": title}, {"memberId": ctx["ids"]["editor"], "search": title}):
            seen = log.page(ctx["outsider"], own, **filters)
            assert seen == {"totalCount": 0, "items": []}, f"{filters} leaked into {ctx['outsider_org']}: {seen}"


# ─── Filters and paging ──────────────────────────────────────────────────────

def test_api_func_015_filters_paging_members_and_csv(ctx):
    admin, editor, slug, ids = ctx["admin"], ctx["editor"], ctx["slug"], ctx["ids"]
    with review.record(editor, admin, "event", ORG) as item:
        title = review.state(admin, item)[1]  # unique, and never renamed
        pending = ok(review.submit(editor, item), "submitting")
        ok(review.approve(admin, pending["id"], ORG), "approving")

        def find(**filters):
            return log.page(admin, slug, **{"search": title, **filters})

        everything = find()
        rows, total = everything["items"], everything["totalCount"]
        assert total == len(rows) >= 3 and all(r["itemId"] == str(item.id) for r in rows), everything
        stamps = [datetime.fromisoformat(r["createdAt"]) for r in rows]
        assert stamps == sorted(stamps, reverse=True), f"not newest first: {stamps}"

        # Each filter alone, then combined.
        mine = find(memberId=ids["editor"])["items"]
        assert {"CREATE", "SUBMIT"} <= {r["action"] for r in mine}, mine
        assert all(r["memberId"] == ids["editor"] for r in mine), mine
        assert [r["action"] for r in find(actions=["SUBMIT"])["items"]] == ["SUBMIT"]
        assert {r["action"] for r in find(actions=["SUBMIT", "APPROVE"])["items"]} == {"SUBMIT", "APPROVE"}
        assert find(itemTypes=["EVENT"])["totalCount"] == total
        assert find(itemTypes=["DATASET"])["totalCount"] == 0
        both = find(memberId=ids["admin"], actions=["APPROVE"], itemTypes=["EVENT"])["items"]
        assert [(r["action"], r["memberId"]) for r in both] == [("APPROVE", ids["admin"])], both
        assert find(memberId=ids["admin"], actions=["SUBMIT"])["totalCount"] == 0
        assert find(search=f"zz-nothing-{uuid.uuid4().hex}")["totalCount"] == 0

        # Dates are days in the caller's timezone, and both ends count.
        today = datetime.now(ZoneInfo(log.TIMEZONE)).date()
        day = {n: (today + timedelta(days=n)).isoformat() for n in (-1, 0, 1)}
        zone = {"timezone": log.TIMEZONE}
        assert find(dateTo=day[0], **zone)["totalCount"] == total, "dateTo=today leaves today out"
        assert find(dateFrom=day[-1], dateTo=day[0], **zone)["totalCount"] == total
        assert find(dateFrom=day[1], **zone)["totalCount"] == 0
        assert find(dateTo=day[-1], **zone)["totalCount"] == 0

        pages = [find(offset=n, limit=1) for n in range(total)]
        assert [r["id"] for p in pages for r in p["items"]] == [r["id"] for r in rows], "pages of 1 do not join up"
        assert {p["totalCount"] for p in pages} == {total}
        assert find(offset=total, limit=10)["items"] == []
        assert len(log.page(admin, slug, limit=1000)["items"]) <= 100, "the page size is not capped at 100"

        people = {m["id"]: m for m in log.members(admin, slug)}
        for who in ("admin", "editor"):
            person = people[ids[who]]
            assert person["isCurrentMember"] and person["actionCount"] > 0 and person["lastActiveAt"], person
            assert person["name"] and "@" not in person["name"], person

        exports = log.page(admin, slug, memberId=ids["admin"], actions=["EXPORT"])["totalCount"]
        file = log.export(admin, slug, search=title)
        table = list(csv.reader(io.StringIO(file["content"].lstrip("\ufeff"))))
        assert file["filename"].endswith(".csv") and file["truncated"] is False, file["filename"]
        assert file["rowCount"] == len(table) - 1 == total, f"{file['rowCount']} rows, file holds {table}"
        assert all(title in row for row in table[1:]), table
        assert log.page(admin, slug, memberId=ids["admin"], actions=["EXPORT"])["totalCount"] > exports, (
            "the export itself was not recorded")
        for n in (ADMIN, EDITOR):
            address = account(n)._credentials[0]
            assert address not in file["content"] and address not in str(rows), f"account {n}'s email is in the log"


def test_api_func_015_csv_escapes_formulas(ctx):
    admin, editor, slug = ctx["admin"], ctx["editor"], ctx["slug"]
    with review.record(editor, admin, "event", ORG, complete=False) as item:
        name = f"=1+1 {review.title()}"
        ok(review.edit(editor, item, name), "renaming to a formula")
        content = log.export(admin, slug, search=name)["content"].lstrip("\ufeff")
    cells = [c for row in csv.reader(io.StringIO(content)) for c in row]
    assert any(c.endswith(name) for c in cells), f"the formula-named row is not in the file: {content}"
    live = [c for c in cells if c.startswith(("=", "+", "-", "@", "\t", "\r"))]
    assert not live, f"a spreadsheet would run these cells: {live}"


def test_api_func_015_no_secrets(ctx):
    admin, editor, slug = ctx["admin"], ctx["editor"], ctx["slug"]
    secrets = [f"zz-secret-{uuid.uuid4().hex}" for _ in range(2)]
    with review.record(editor, admin, "aimodel", ORG) as item:
        title = review.state(admin, item)[1]
        versions = ok(editor.gql("query($id: Int!){ getAiModel(modelId: $id){ versions { id } } }",
                                 {"id": int(item.id)}, slug), "getAiModel")["versions"]
        ok(editor.gql("mutation($i: CreateVersionProviderInput!){ createVersionProvider(input:$i){ success errors { nonFieldErrors } } }",
                      {"i": {"versionId": int(versions[0]["id"]), "provider": "CUSTOM", "apiAuthType": "BEARER",
                             "apiKey": secrets[0], "hfAuthToken": secrets[1],
                             "apiEndpointUrl": "https://example.org/zz-auto"}}, slug), "createVersionProvider")
        rows = log.rows_of(admin, slug, "aimodel", item.id)
        content = log.export(admin, slug, search=title)["content"]
    assert rows and title in content, "nothing was recorded for the model, so this proves nothing"
    assert not [s for s in secrets if s in str(rows) or s in content], "a credential reached the activity log"


# ─── Downloads ───────────────────────────────────────────────────────────────

def test_api_func_015_downloads(ctx, anon_api_client):
    admin, slug, ids = ctx["admin"], ctx["slug"], ctx["ids"]
    dataset, resource = review.published_parent(admin, ORG)
    try:
        path = f"/api/download/resource/{resource}"
        for who, caller in (("the editor", ctx["editor"]), ("anonymous", None), ("anonymous", None),
                            ("a non-member", ctx["outsider"])):
            headers = {}
            if caller:
                caller._renew()
                headers = {"Authorization": caller.client.session.headers["Authorization"]}
            resp = anon_api_client.get(path, headers=headers, allow_redirects=False)
            assert resp.status_code in (200, 302), f"download by {who}: HTTP {resp.status_code} {resp.text[:200]}"
        rows = [r for r in log.rows_of(admin, slug, "dataset", dataset) if r["action"] == "DOWNLOAD"]
    finally:
        review.remove(admin, review.Record("dataset", dataset, ORG))
    named = [r for r in rows if r["memberId"]]
    unnamed = [r for r in rows if not r["memberId"]]
    assert [r["memberId"] for r in named] == [ids["editor"]], f"only the member is named: {rows}"
    assert [(r["memberName"], r["count"]) for r in unnamed] == [(log.OUTSIDE, 3)], (
        f"two anonymous and one non-member download should be one unnamed row: {unnamed}")
    assert account(OUTSIDER)._credentials[0] not in str(rows)
