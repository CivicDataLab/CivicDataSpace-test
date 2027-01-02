# tests/api/review.py
#
# Editors submit for review, org admins publish. Every name of that GraphQL
# contract lives here, with one adapter per kind of item, for test_api_198,
# test_api_func_011/012, prv_032, prv_func_320 and the older publish tests.
#
# Accounts on dev (checked at run time by team()): 5 admin and 4 editor of
# test_org_5; 4 admin and 5 viewer of test_org_4; 2 has no role in either and
# administers other organizations.

import uuid
from collections import namedtuple
from contextlib import contextmanager

import pytest

from tests.api import collaborative_links as links
from tests.api import publications as pub
from tests.api import publish_ready
from tests.api.aimodel_files import account, upload
from tests.api.smoke.test_api_056_org_role_matrix import UPDATE

# TODO: fill in both numbers once the pull requests exist; until then every test marked with these skips.
BE_PR = "DataSpaceBackend#414"
FE_PR = "DataSpaceFrontend#611"
needs_review_api = pytest.mark.deployed_pr(BE_PR)
needs_review_ui = pytest.mark.deployed_pr(FE_PR, site="HOME_URL_DEV")
# Unpublish requests came after the review flow, in their own pull requests (same TODO).
BE_UNPUB_PR = "DataSpaceBackend#416"
FE_UNPUB_PR = "DataSpaceFrontend#613"
needs_unpublish_api = pytest.mark.deployed_pr(BE_UNPUB_PR)
needs_unpublish_ui = pytest.mark.deployed_pr(FE_UNPUB_PR, site="HOME_URL_DEV")
# So did the "what changed since the last review" view.
BE_CHANGES_PR = "DataSpaceBackend#417"
BE_FILE_CHANGES_PR = "DataSpaceBackend#418"
FE_CHANGES_PR = "DataSpaceFrontend#614"
needs_changes_api = pytest.mark.deployed_pr(BE_CHANGES_PR)
needs_file_changes_api = pytest.mark.deployed_pr(BE_FILE_CHANGES_PR)
needs_changes_ui = pytest.mark.deployed_pr(FE_CHANGES_PR, site="HOME_URL_DEV")

ORG, ADMIN, EDITOR = "test_org_5", 5, 4
VIEWER_ORG, VIEWER_ORG_ADMIN, VIEWER = "test_org_4", 4, 5
OUTSIDER = 2

# kind -> (ReviewItemType, query field, id argument, its type, title field)
KINDS = {
    "dataset": ("DATASET", "getDataset", "datasetId", "UUID!", "title"),
    "prompt": ("DATASET", "getDataset", "datasetId", "UUID!", "title"),
    "aimodel": ("AI_MODEL", "getAiModel", "modelId", "Int!", "displayName"),
    "usecase": ("USE_CASE", "useCase", "pk", "ID!", "title"),
    "collaborative": ("COLLABORATIVE", "collaborative", "pk", "ID!", "title"),
    "publication": ("PUBLICATION", "getPublication", "publicationId", "UUID!", "title"),
    "event": ("EVENT", "event", "eventId", "UUID!", "name"),
    "chart": ("CHART", "resourceChart", "chartDetailsId", "UUID!", "name"),
    "chartimage": ("CHART_IMAGE", "resourceChartImage", "imageId", "UUID!", "name"),
}
CHARTS = ("chart", "chartimage")  # live on a dataset but follow their own state
# Kinds the backend checks for completeness before a submit; charts have no publish check today.
HAS_READINESS = ("dataset", "prompt", "usecase", "collaborative", "publication", "event")

DELETE = {  # kind -> (mutation, variable type, selection)
    "dataset": ("deleteDataset(datasetId: $id)", "UUID!", ""),
    "prompt": ("deleteDataset(datasetId: $id)", "UUID!", ""),
    "aimodel": ("deleteAiModel(modelId: $id)", "Int!", "{ success errors { nonFieldErrors } }"),
    "usecase": ("deleteUseCase(useCaseId: $id)", "String!", ""),
    "collaborative": ("deleteCollaborative(collaborativeId: $id)", "String!", ""),
    "publication": ("deletePublication(publicationId: $id)", "UUID!", "{ success errors { nonFieldErrors } }"),
    "event": ("deleteEvent(eventId: $id)", "UUID!", "{ success errors { nonFieldErrors } }"),
    "chart": ("deleteResourceChart(chartId: $id)", "UUID!", ""),
    "chartimage": ("deleteResourceChartImage(resourceChartImageId: $id)", "UUID!", ""),
}

REVIEW = ("id itemType itemId itemTitle datasetId state note submittedByName submittedAt "
          "reviewedByName reviewedAt")
UNPUB_REVIEW = REVIEW + " action requestNote"  # only a backend with unpublish requests has these two

FAILED = "... on OperationInfo { messages { message } }"

# org: organization name or None; parent/resource: the dataset (and its file) a chart sits on
Record = namedtuple("Record", "kind id org parent resource", defaults=(None, None, None))


# ─── Reading answers ─────────────────────────────────────────────────────────

def refusal(body):
    """Why the call was refused, or None when it went through.

    Covers a top-level error, `success: false`, an OperationInfo and a bare
    `false`. A document the schema rejects is not a refusal: its error has no
    `path`, and counting it would let a renamed field pass every test.
    """
    errors = body.get("errors")
    if errors:
        assert all(e.get("path") for e in errors), f"the request itself is invalid: {errors}"
        return "; ".join(e.get("message", "") for e in errors)
    for payload in (body.get("data") or {}).values():
        if payload is False:
            return "returned false"
        if isinstance(payload, dict):
            if payload.get("success") is False:
                return "; ".join((payload.get("errors") or {}).get("nonFieldErrors") or ["success: false"])
            if payload.get("messages"):
                return "; ".join(m.get("message", "") for m in payload["messages"])
    return None


def assert_refused(body, what, permission=True, top_level=False):
    """`permission`: the reason must say so. `top_level`: it must be a GraphQL error, as the review calls promise."""
    reason = refusal(body)
    assert reason is not None, f"{what} was not refused: {body}"
    # A dataset delete is refused by the older role rule first, in its own words.
    named = "permission" in reason.lower() or "required role" in reason.lower()
    assert not permission or named, f"{what} was refused for another reason: {reason}"
    assert not top_level or body.get("errors"), f"{what} was refused as data, not as a GraphQL error: {body}"


def ok(body, what):
    """The first field of an answer that must have gone through."""
    reason = refusal(body)
    assert reason is None, f"{what} was refused: {reason}"
    return next(iter(body["data"].values()))


def review_flow_live(api):
    """True when this backend has the review flow, so older tests can expect the rule it serves."""
    body = api.gql('{ __type(name: "ReviewItemType") { name } }')
    assert not body.get("errors"), f"asking the schema for ReviewItemType failed: {body['errors']}"
    return body["data"]["__type"] is not None


# ─── Accounts ────────────────────────────────────────────────────────────────

def roles(api):
    """{organization name: role name} for every organization the account is in."""
    body = api.gql("{ userPermissions { organizations { organizationName roleName } } }")
    assert not body.get("errors"), f"reading roles failed: {body['errors']}"
    return {o["organizationName"]: o["roleName"] for o in body["data"]["userPermissions"]["organizations"]}


def team():
    """{"admin", "editor", "viewer", "outsider"} -> ProviderAPI, after checking each really holds that role."""
    apis = {n: account(n) for n in (ADMIN, EDITOR, OUTSIDER)}
    held = {n: roles(api) for n, api in apis.items()}
    assert held[ADMIN].get(ORG) == "admin" and held[ADMIN].get(VIEWER_ORG) == "viewer", f"account {ADMIN}: {held[ADMIN]}"
    assert held[EDITOR].get(ORG) == "editor" and held[EDITOR].get(VIEWER_ORG) == "admin", f"account {EDITOR}: {held[EDITOR]}"
    assert ORG not in held[OUTSIDER] and VIEWER_ORG not in held[OUTSIDER], f"account {OUTSIDER}: {held[OUTSIDER]}"
    own = next((name for name, role in held[OUTSIDER].items() if role == "admin"), None)
    assert own, f"account {OUTSIDER} administers no organization, so it cannot stand for another org's admin"
    # The outsider cannot look these two slugs up itself, and needs them to forge the header.
    for name in (ORG, VIEWER_ORG):
        apis[OUTSIDER]._slugs[name] = apis[ADMIN].org_slug(name)
    return {"admin": apis[ADMIN], "editor": apis[EDITOR], "viewer": apis[ADMIN], "outsider": apis[OUTSIDER],
            "outsider_org": own}


def title():
    return f"zz-auto-rv-{uuid.uuid4().hex[:8]}"


# ─── Records ─────────────────────────────────────────────────────────────────

def make(api, kind, org, complete=True, parent=None):
    """A draft made by `api` in `org` (None: the account's own). `complete` fills what publishing asks for.

    Charts need `parent`, the (dataset id, resource id) they sit on.
    """
    name = title()
    owner = api._owner(org)
    api._renew()
    if kind in CHARTS:
        dataset, resource = parent
        if kind == "chart":
            made = ok(api.gql("mutation($i: ResourceChartInput!){ createResourceChart(chartInput:$i){ ... on TypeResourceChart { id } " + FAILED + " } }",
                              {"i": {"resource": resource, "name": name, "type": "BAR"}}, owner), "createResourceChart")
        elif complete:
            made = ok(upload(api, "mutation($i: ResourceChartImageInput!){ createResourceChartImage(input:$i){ ... on TypeResourceChartImage { id } " + FAILED + " } }",
                             {"i": {"dataset": dataset, "image": None, "name": name}}, "variables.i.image", "qa.png",
                             publish_ready.PNG_1PX), "createResourceChartImage")
        else:
            made = ok(api.gql("mutation($d: UUID!){ addResourceChartImage(dataset:$d){ ... on TypeResourceChartImage { id } " + FAILED + " } }",
                              {"d": dataset}, owner), "addResourceChartImage")
        return Record(kind, made["id"], org, dataset, resource)
    if kind == "prompt":
        made = ok(api.gql("mutation{ addDataset(createInput:{datasetType: PROMPT}){ success data { id } } }", org=owner), "addDataset")
        record_id = made["data"]["id"]
        ok(api.gql("mutation($i: UpdateDatasetInput!){ updateDataset(updateDatasetInput:$i){ __typename } }",
                   {"i": {"dataset": record_id, "title": name}}, owner), "updateDataset")
    else:
        record_id = api.create_draft(kind, name, org)
    record = Record(kind, record_id, org)
    if complete:
        try:
            _complete(api, record, name)
        except BaseException:
            api.delete("dataset" if kind == "prompt" else kind, record_id, org)
            raise
    return record


def _complete(api, record, name):
    api._renew()
    client, kind, rid = api.client, record.kind, record.id
    if kind in ("dataset", "prompt"):
        publish_ready.make_dataset_publishable(client, rid, tags=("zz-auto",))
    elif kind == "usecase":
        publish_ready.make_use_case_publishable(client, rid)
    elif kind == "collaborative":
        publish_ready.make_collaborative_publishable(client, rid)
    elif kind == "event":
        publish_ready.make_event_publishable(client, rid)
    elif kind == "publication":
        done = pub.update(client, rid, **{**pub.complete_fields(client), "title": name})
        assert done["success"], done
    elif kind == "aimodel":
        sector = ok(api.gql("{ sectors { id } }"), "sectors")[0]["id"]
        ok(api.gql("mutation($i: UpdateAIModelInput!){ updateAiModel(input:$i){ success errors { nonFieldErrors } } }",
                   {"i": {"id": int(rid), "description": "zz-auto review check", "sectors": [sector]}}), "updateAiModel")
        version = ok(api.gql("mutation($i: CreateAIModelVersionInput!){ createAiModelVersion(input:$i){ success errors { nonFieldErrors } data { id } } }",
                             {"i": {"modelId": int(rid), "version": "1.0"}}), "createAiModelVersion")["data"]["id"]
        ok(api.gql("mutation($i: CreateVersionProviderInput!){ createVersionProvider(input:$i){ success errors { nonFieldErrors } } }",
                   {"i": {"versionId": version, "provider": "CUSTOM", "apiAuthType": "NONE", "isPrimary": True,
                          "apiEndpointUrl": "https://example.org/zz-auto"}}), "createVersionProvider")


def published_parent(api, org):
    """(dataset id, resource id) of a dataset `api` publishes for charts to sit on."""
    dataset = make(api, "dataset", org)
    ok(publish(api, dataset), "publishDataset")
    resources = ok(api.gql("query($d: UUID!){ getDataset(datasetId:$d){ resources { id } } }", {"d": dataset.id}), "getDataset")
    return dataset.id, resources["resources"][0]["id"]


def _variable(record):
    return int(record.id) if record.kind == "aimodel" else record.id


def publish(api, record, on=True):
    """Publish (or, with on=False, unpublish) directly; returns the whole body."""
    kind, owner = record.kind, api._owner(record.org)
    if kind == "aimodel":
        return api.gql("mutation($i: UpdateAIModelInput!){ updateAiModel(input:$i){ success errors { nonFieldErrors } } }",
                       {"i": {"id": int(record.id), "isPublic": on, "status": "ACTIVE" if on else "REGISTERED"}}, owner)
    if kind == "chart":
        field = "publishResourceChart" if on else "unpublishResourceChart"
        return api.gql("mutation($id: UUID!){ %s(chartId:$id) }" % field, {"id": record.id}, owner)
    if kind == "chartimage":
        field = "publishResourceChartImage" if on else "unpublishResourceChartImage"
        return api.gql("mutation($id: UUID!){ %s(resourceChartImageId:$id) }" % field, {"id": record.id}, owner)
    return links.switch(api, "dataset" if kind == "prompt" else kind, record.id, publish=on)


def _read(caller, record):
    _, field, arg, gql_type, name = KINDS[record.kind]
    extra = " isPublic isActive" if record.kind == "aimodel" else ""
    query = "query($id: %s){ %s(%s: $id){ status %s%s } }" % (gql_type, field, arg, name, extra)
    if hasattr(caller, "gql"):
        return caller.gql(query, {"id": _variable(record)}, caller._owner(record.org) if record.org else None)
    return pub.gql(caller, query, {"id": _variable(record)})


def state(api, record):
    """("DRAFT" or "PUBLISHED", title) as `api`, who may see drafts, reads it."""
    row = ok(_read(api, record), f"reading {record.kind} {record.id}")
    status = row["status"]
    if record.kind == "aimodel":
        live = row["isPublic"] and row["isActive"] and status in ("ACTIVE", "APPROVED")
        status = "PUBLISHED" if live else "DRAFT"
    return status, row[KINDS[record.kind][4]]


def visible(anonymous_client, record):
    """Whether a caller with no account can open it."""
    body = _read(anonymous_client, record)
    row = (body.get("data") or {}).get(KINDS[record.kind][1])
    return bool(row) and not body.get("errors")


def edit(api, record, new_title):
    """Rename it, through the mutation the editor page uses."""
    kind, owner = record.kind, api._owner(record.org)
    if kind == "chart":
        return api.gql("mutation($i: ResourceChartInput!){ editResourceChart(chartInput:$i){ __typename "
                       "... on OperationInfo { messages { message } } } }",
                       {"i": {"chartId": record.id, "resource": record.resource, "name": new_title}}, owner)
    if kind == "chartimage":
        return api.gql("mutation($i: ResourceChartImageInputPartial!){ updateResourceChartImage(input:$i){ __typename "
                       "... on OperationInfo { messages { message } } } }",
                       {"i": {"id": record.id, "dataset": record.parent, "name": new_title}}, owner)
    query, variables = UPDATE["dataset" if kind == "prompt" else kind]
    return api.gql(query, variables(record.id, new_title), owner)


def delete(api, record):
    """The delete mutation's whole body, for tests that expect a refusal."""
    mutation, var_type, selection = DELETE[record.kind]
    return api.gql("mutation($id: %s){ %s %s }" % (var_type, mutation, selection),
                   {"id": _variable(record)}, api._owner(record.org))


def remove(admin, record):
    """Unpublish, then delete: deleting while published leaves the record in search (DataSpaceBackend#396)."""
    publish(admin, record, on=False)
    reason = refusal(delete(admin, record))
    assert reason is None, f"could not delete {record.kind} {record.id} from dev: {reason}"


@contextmanager
def record(api, publisher, kind, org, parent=None, complete=True):
    """A record made by `api`, withdrawn, unpublished and deleted by `publisher` afterwards."""
    made = make(api, kind, org, complete, parent)
    try:
        yield made
    finally:
        withdraw(publisher, made)  # refused when nothing is pending
        remove(publisher, made)


@pytest.fixture(scope="module", name="team")
def team_fixture():
    return team()


@pytest.fixture(scope="module")
def parents():
    """get(publisher, org, kind) -> the chart parent of that organization, or None for other kinds."""
    made = {}

    def get(publisher, org, kind):
        if kind not in CHARTS:
            return None
        if org not in made:
            made[org] = (publisher, published_parent(publisher, org))
        return made[org][1]

    yield get
    for org, (publisher, (dataset, _)) in made.items():
        remove(publisher, Record("dataset", dataset, org))


# ─── The review calls ────────────────────────────────────────────────────────

def _item(api, mutation, record, org=None):
    return api.gql(
        "mutation($t: ReviewItemType!, $i: String!){ %s(itemType: $t, itemId: $i){ %s } }" % (mutation, REVIEW),
        {"t": KINDS[record.kind][0], "i": str(record.id)}, api._owner(org or record.org))


def submit(api, record):
    return _item(api, "submitForReview", record)


def withdraw(api, record):
    return _item(api, "withdrawReview", record)


def approve(api, review_id, org):
    """`org` is the organization name sent in the header, which need not be the item's."""
    return api.gql("mutation($r: ID!){ approveReview(reviewId: $r){ %s } }" % REVIEW, {"r": review_id}, api._owner(org))


def send_back(api, review_id, org, note):
    return api.gql("mutation($r: ID!, $n: String!){ sendBackReview(reviewId: $r, note: $n){ %s } }" % REVIEW,
                   {"r": review_id, "n": note}, api._owner(org))


def request_unpublish(api, record, note):
    """An editor asks an admin to take a live item down."""
    return api.gql(
        "mutation($t: ReviewItemType!, $i: String!, $n: String!){ requestUnpublish(itemType: $t, itemId: $i, note: $n){ %s } }"
        % UNPUB_REVIEW, {"t": KINDS[record.kind][0], "i": str(record.id), "n": note}, api._owner(record.org))


def changes_body(api, review_id, org):
    """What differs from the version the item was last reviewed as."""
    return api.gql("query($r: ID!){ reviewChanges(reviewId: $r){ baselineAt changes { label before after } } }",
                   {"r": review_id}, api._owner(org))


def access_body(api, record, fields=REVIEW):
    return api.gql("query($t: ReviewItemType!, $i: String!){ publishAccess(itemType: $t, itemId: $i){ canPublish review { %s } } }" % fields,
                   {"t": KINDS[record.kind][0], "i": str(record.id)}, api._owner(record.org))


def access(api, record, fields=REVIEW):
    """{"canPublish": bool, "review": latest review or None}."""
    return ok(access_body(api, record, fields), f"publishAccess of {record.kind} {record.id}")


def reviews_body(api, org, review_state=None, fields=REVIEW):
    return api.gql("query($s: ReviewState){ publishReviews(state: $s){ %s } }" % fields, {"s": review_state}, api._owner(org))


def can_publish_here(api, org):
    body = api.gql("{ canPublishHere }", org=api._owner(org))
    assert not body.get("errors"), f"canPublishHere failed: {body['errors']}"
    return body["data"]["canPublishHere"]  # not ok(): false is an answer here, not a refusal
