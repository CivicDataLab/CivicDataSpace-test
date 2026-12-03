# tests/api/smoke/test_api_090_usecase_dashboards.py
#
# Use case dashboards: add one, add several, rename, relink and delete, each
# read back through usecaseDashboards; checkDashboardLink answers what a save
# would. Links must be https on an allowed host (DASHBOARD_EMBED_ORIGINS,
# DataSpaceBackend#216/#322), and a batch with one refused link saves none.
# A signed-in user with no role in the use case's org, and an anonymous caller,
# cannot change the dashboards. Account 2 owns one draft in "test org 2" for
# the module; it is deleted at teardown, which removes its dashboards.

import uuid

import pytest

from tests.api import usecase_links as links
from tests.api.publications import gql

pytestmark = [pytest.mark.api, pytest.mark.smoke]

ALLOWED = "https://public.tableau.com/views/zz-auto-{}"
REFUSED = "https://zz-auto-not-allowed.example.com/{}"
NOT_ALLOWED_MESSAGE = "This dashboard link is not allowed."

RESULT = "success errors { nonFieldErrors fieldErrors { field messages } }"
ROW = "id name link usecaseId embedUrl"
ADD = f"mutation($u: Int!, $n: String, $l: String){{ addUsecaseDashboard(usecaseId:$u, name:$n, link:$l){{ {RESULT} data {{ {ROW} }} }} }}"
ADD_MANY = f"mutation($i: AddUseCaseDashboardsInput!){{ addUsecaseDashboards(input:$i){{ {RESULT} data {{ {ROW} }} }} }}"
UPDATE = f"mutation($id: String!, $n: String, $l: String){{ updateUsecaseDashboard(id:$id, name:$n, link:$l){{ {RESULT} data {{ {ROW} }} }} }}"
DELETE = f"mutation($id: Int!){{ deleteUsecaseDashboard(id:$id){{ {RESULT} data }} }}"
LIST = f"query($u: Int!){{ usecaseDashboards(usecaseId:$u){{ {ROW} }} }}"
CHECK = "query($l: String!){ checkDashboardLink(link:$l){ allowed embedUrl message } }"


@pytest.fixture(scope="module")
def setup():
    owner, outsider, org = links.accounts()
    body = links.create(owner, org, links.new_title())
    assert not body.get("errors"), f"createUseCase failed: {body['errors']}"
    uc_id = body["data"]["createUseCase"]["id"]
    yield {"owner": owner, "outsider": outsider, "uc": uc_id}
    links.delete(owner, use_case_id=uc_id)


def tag():
    return uuid.uuid4().hex[:8]


def stored(s):
    """{dashboard id: (name, link)} of the draft, as the owner reads them."""
    body = s["owner"].gql(LIST, {"u": int(s["uc"])})
    assert not body.get("errors"), f"usecaseDashboards({s['uc']}) failed: {body['errors']}"
    return {d["id"]: (d["name"], d["link"]) for d in body["data"]["usecaseDashboards"]}


def ok(body, field):
    result = links.payload(body, field)
    assert result["success"] is True, f"{field} refused: {result['errors']}"
    return result["data"]


def add(s, name, link):
    return ok(s["owner"].gql(ADD, {"u": int(s["uc"]), "n": name, "l": link}), "addUsecaseDashboard")


def test_check_dashboard_link(setup, anon_graphql_client):
    owner, t = setup["owner"], tag()

    def check(link):
        body = owner.gql(CHECK, {"l": link})
        assert not body.get("errors"), f"checkDashboardLink({link!r}) failed: {body['errors']}"
        return body["data"]["checkDashboardLink"]

    good = ALLOWED.format(t)
    assert check(good) == {"allowed": True, "embedUrl": good, "message": None}, f"{good} was not allowed: {check(good)}"
    bare = good[len("https://"):]
    assert check(bare)["embedUrl"] == good, f"{bare!r} without a scheme should embed as {good}: {check(bare)}"
    for bad in (REFUSED.format(t), good.replace("https://", "http://"), f"https://evil.example.com\\@{bare}"):
        assert check(bad) == {"allowed": False, "embedUrl": None, "message": NOT_ALLOWED_MESSAGE}, (
            f"{bad!r} should be refused with {NOT_ALLOWED_MESSAGE!r}: {check(bad)}")

    anon = gql(anon_graphql_client, CHECK, {"l": good})
    assert anon.get("errors") and not (anon.get("data") or {}).get("checkDashboardLink"), (
        f"an anonymous caller ran checkDashboardLink: {anon}")


def test_dashboard_add_rename_relink_delete(setup):
    s, owner, t = setup, setup["owner"], tag()
    name, link, link2 = f"zz-auto-dash-{t}", ALLOWED.format(t), ALLOWED.format(f"{t}-2")
    made = add(s, name, link)
    assert (made["name"], made["link"], made["usecaseId"], made["embedUrl"]) == (name, link, s["uc"], link), (
        f"addUsecaseDashboard on use case {s['uc']} answered {made}")
    dash = made["id"]
    assert stored(s).get(dash) == (name, link), f"dashboard {dash} not stored on use case {s['uc']}: {stored(s)}"

    ok(owner.gql(UPDATE, {"id": dash, "n": f"{name}-renamed"}), "updateUsecaseDashboard")
    assert stored(s)[dash] == (f"{name}-renamed", link), f"dashboard {dash}: a rename should keep the link: {stored(s)}"

    refused = owner.gql(UPDATE, {"id": dash, "l": REFUSED.format(t)})
    assert links.refused(refused, "updateUsecaseDashboard"), f"dashboard {dash} took a refused link: {refused}"
    assert stored(s)[dash] == (f"{name}-renamed", link), f"dashboard {dash} changed on a refused link: {stored(s)}"

    ok(owner.gql(UPDATE, {"id": dash, "l": link2}), "updateUsecaseDashboard")
    assert stored(s)[dash] == (f"{name}-renamed", link2), f"dashboard {dash} was not relinked to {link2}: {stored(s)}"

    deleted = ok(owner.gql(DELETE, {"id": int(dash)}), "deleteUsecaseDashboard")
    assert deleted is True, f"deleteUsecaseDashboard({dash}) on use case {s['uc']} answered {deleted!r}"
    assert dash not in stored(s), f"dashboard {dash} is still on use case {s['uc']} after delete: {stored(s)}"


def test_add_dashboards_saves_all_or_none(setup):
    s, owner, t = setup, setup["owner"], tag()
    rows = [{"name": f"zz-auto-dash-{t}-a", "link": ALLOWED.format(f"{t}-a")},
            {"name": f"zz-auto-dash-{t}-b", "link": ALLOWED.format(f"{t}-b")}]
    before = stored(s)

    mixed = owner.gql(ADD_MANY, {"i": {"usecaseId": int(s["uc"]), "dashboards": [rows[0], {**rows[1], "link": REFUSED.format(t)}]}})
    assert links.refused(mixed, "addUsecaseDashboards"), f"a batch with a refused link was accepted: {mixed}"
    assert stored(s) == before, f"use case {s['uc']}: a refused batch saved dashboards: {before} -> {stored(s)}"

    made = ok(owner.gql(ADD_MANY, {"i": {"usecaseId": int(s["uc"]), "dashboards": rows}}), "addUsecaseDashboards")
    want = {(r["name"], r["link"]) for r in rows}
    assert {(d["name"], d["link"]) for d in made} == want, f"addUsecaseDashboards answered {made}"
    now = stored(s)
    assert {now.get(d["id"]) for d in made} == want, f"use case {s['uc']}: batch not stored: {now}"
    for d in made:
        ok(owner.gql(DELETE, {"id": int(d["id"])}), "deleteUsecaseDashboard")


@pytest.mark.parametrize("caller", ["outsider", "anonymous"])
def test_caller_without_a_role_cannot_change_dashboards(setup, anon_graphql_client, caller):
    s, t = setup, tag()
    dash = add(s, f"zz-auto-dash-{t}", ALLOWED.format(t))["id"]
    before = stored(s)

    def send(query, variables):
        if caller == "outsider":
            return s["outsider"].gql(query, variables)
        return gql(anon_graphql_client, query, variables)

    attempts = {
        "addUsecaseDashboard": send(ADD, {"u": int(s["uc"]), "n": f"zz-auto-{caller}", "l": ALLOWED.format(caller)}),
        "addUsecaseDashboards": send(ADD_MANY, {"i": {"usecaseId": int(s["uc"]), "dashboards": [
            {"name": f"zz-auto-{caller}", "link": ALLOWED.format(caller)}]}}),
        "updateUsecaseDashboard": send(UPDATE, {"id": dash, "n": f"zz-auto-{caller}"}),
        "deleteUsecaseDashboard": send(DELETE, {"id": int(dash)}),
    }
    allowed = {name: body for name, body in attempts.items() if not links.refused(body, name)}
    assert not allowed, f"{caller} changed use case {s['uc']}'s dashboards through {sorted(allowed)}: {allowed}"
    assert stored(s) == before, f"{caller}'s refused calls changed use case {s['uc']}'s dashboards: {before} -> {stored(s)}"
    ok(s["owner"].gql(DELETE, {"id": int(dash)}), "deleteUsecaseDashboard")
