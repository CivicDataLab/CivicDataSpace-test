# tests/api/functional/test_api_func_012_review_roles_and_side_doors.py
#
# Around the walk in test_api_func_011: who else may not act on a review (a
# view-only member, someone with no role, another organization's admin), what
# an admin's direct publish does to a pending one, readiness at submit and at
# approval, the ways an editor could change or publish an item without the
# publish button, linking an organization's own drafts, and that items outside
# any organization behave as before.
# Accounts: tests/api/review.py. Not `readonly`: it writes.

import pytest

from tests.api import collaborative_links as links
from tests.api import publications as pub
from tests.api import review
from tests.api.aimodel_files import CSV, upload
from tests.api.review import (ORG, VIEWER_ORG, assert_refused, ok, parents, refusal,  # noqa: F401 (fixtures)
                              team_fixture)

pytestmark = [pytest.mark.api, pytest.mark.functional, review.needs_review_api]

NOTE = "zz-auto: not yet"


def _not_listed(body, review_id, what):
    """publishReviews must either refuse the caller or leave this review out."""
    if refusal(body) is None:
        assert review_id not in [r["id"] for r in body["data"]["publishReviews"]], f"{what} lists review {review_id}"


def _pending(publisher, item, status="DRAFT"):
    found = review.access(publisher, item)["review"]
    assert found["state"] == "PENDING", f"{item.kind} {item.id}: the review is {found}"
    assert review.state(publisher, item)[0] == status, f"{item.kind} {item.id} is no longer {status}"


def test_api_func_012_who_can_publish_here(team):
    editor, admin, outsider = team["editor"], team["admin"], team["outsider"]
    answers = {
        "editor in their editor org": (review.can_publish_here(editor, ORG), False),
        "admin in their org": (review.can_publish_here(admin, ORG), True),
        "editor in the org they administer": (review.can_publish_here(editor, VIEWER_ORG), True),
        "viewer": (review.can_publish_here(team["viewer"], VIEWER_ORG), False),
        "editor outside any organization": (review.can_publish_here(editor, None), True),
    }
    wrong = {who: got for who, (got, want) in answers.items() if got is not want}
    assert not wrong, f"canPublishHere is wrong for {wrong}"
    body = outsider.gql("{ canPublishHere }", org=outsider._owner(ORG))
    assert refusal(body) is not None or body["data"]["canPublishHere"] is False, f"outsider: {body}"
    assert ok(review.reviews_body(editor, None), "publishReviews without an organization") == []


@pytest.mark.parametrize("kind", list(review.KINDS))
def test_api_func_012_outsiders_and_other_admins_cannot_act(team, parents, kind):
    """Then the admin publishes directly, which closes the review they could not touch."""
    editor, admin, outsider = team["editor"], team["admin"], team["outsider"]
    parent = parents(admin, ORG, kind)
    with review.record(admin, admin, kind, ORG, parent) as item:
        what = f"{kind} {item.id}"
        review_id = ok(review.submit(editor, item), f"submitting {what}")["id"]
        for step, body in (("publishing", review.publish(outsider, item)),
                           ("unpublishing", review.publish(outsider, item, on=False)),
                           ("submitting", review.submit(outsider, item)),
                           ("withdrawing", review.withdraw(outsider, item)),
                           ("approving", review.approve(outsider, review_id, ORG)),
                           ("approving as their own org's admin", review.approve(outsider, review_id, team["outsider_org"])),
                           ("sending back", review.send_back(outsider, review_id, ORG, NOTE)),
                           ("sending back as their own org's admin",
                            review.send_back(outsider, review_id, team["outsider_org"], NOTE))):
            assert_refused(body, f"outsider {step} {what}")
        # "does not exist" is a fair answer to someone who may not see the draft.
        assert_refused(review.access_body(outsider, item), f"outsider reading the review of {what}", permission=False)
        _not_listed(review.reviews_body(outsider, team["outsider_org"]), review_id, "the outsider's own organization")
        _not_listed(review.reviews_body(outsider, ORG), review_id, "an outsider sending this organization's header")
        _pending(admin, item)

        ok(review.publish(admin, item), f"admin publishing pending {what}")
        assert review.state(admin, item)[0] == "PUBLISHED", f"the admin could not publish pending {what}"
        closed = review.access(admin, item)["review"]
        assert closed["state"] != "PENDING", f"{what} is published and its review still waits: {closed}"
        assert_refused(review.approve(admin, review_id, ORG), f"approving the closed review of {what}",
                       permission=False, top_level=True)


@pytest.mark.parametrize("kind", list(review.KINDS))
def test_api_func_012_view_only_member_cannot_act(team, parents, kind):
    publisher, viewer = team["editor"], team["viewer"]  # account 4 administers this org, account 5 views it
    parent = parents(publisher, VIEWER_ORG, kind)
    with review.record(publisher, publisher, kind, VIEWER_ORG, parent) as item:
        what = f"{kind} {item.id}"
        review_id = ok(review.submit(publisher, item), f"submitting {what}")["id"]
        for step, body in (("publishing", review.publish(viewer, item)),
                           ("unpublishing", review.publish(viewer, item, on=False)),
                           ("submitting", review.submit(viewer, item)),
                           ("withdrawing", review.withdraw(viewer, item)),
                           ("approving", review.approve(viewer, review_id, VIEWER_ORG)),
                           ("sending back", review.send_back(viewer, review_id, VIEWER_ORG, NOTE))):
            assert_refused(body, f"viewer {step} {what}")
        _not_listed(review.reviews_body(viewer, VIEWER_ORG), review_id, "a view-only member")
        _pending(publisher, item)


@pytest.mark.parametrize("kind", review.HAS_READINESS)
def test_api_func_012_incomplete_item_cannot_be_submitted(team, kind):
    editor, admin = team["editor"], team["admin"]
    with review.record(editor, admin, kind, ORG, complete=False) as item:
        assert_refused(review.submit(editor, item), f"submitting incomplete {kind} {item.id}",
                       permission=False, top_level=True)
        assert review.access(editor, item)["review"] is None, f"a refused submit of {kind} {item.id} left a review"
        assert review.state(admin, item)[0] == "DRAFT"


def _drop_datasets(api, item):
    field = {"usecase": "updateUsecaseDatasets(useCaseId: $i, datasetIds: [])",
             "collaborative": "updateCollaborativeDatasets(collaborativeId: $i, datasetIds: [])"}[item.kind]
    return api.gql("mutation($i: String!){ %s { __typename ... on OperationInfo { messages { message } } } }" % field,
                   {"i": item.id})


def _drop_tags(api, item):
    return api.gql("mutation($i: UpdateMetadataInput!){ addUpdateDatasetMetadata(updateMetadataInput:$i){ success errors { nonFieldErrors } } }",
                   {"i": {"dataset": item.id, "metadata": [], "tags": []}})


@pytest.mark.parametrize("kind,spoil", [("dataset", _drop_tags), ("usecase", _drop_datasets),
                                        ("collaborative", _drop_datasets)])
def test_api_func_012_approval_checks_readiness_again(team, kind, spoil):
    editor, admin = team["editor"], team["admin"]
    with review.record(editor, admin, kind, ORG) as item:
        review_id = ok(review.submit(editor, item), f"submitting {kind} {item.id}")["id"]
        ok(spoil(admin, item), f"admin making {kind} {item.id} incomplete")
        assert_refused(review.approve(admin, review_id, ORG), f"approving incomplete {kind} {item.id}",
                       permission=False, top_level=True)
        _pending(admin, item)


# ─── Changing a pending item through its parts ───────────────────────────────

def _metadata(api, item):
    return api.gql("mutation($i: UpdateMetadataInput!){ addUpdateDatasetMetadata(updateMetadataInput:$i){ success errors { nonFieldErrors } } }",
                   {"i": {"dataset": item.id, "metadata": [], "description": "zz-auto changed"}})


def _file(api, item):
    api._renew()
    return upload(api, "mutation($i: CreateFileResourceInput!){ createFileResources(fileResourceInput:$i){ id } }",
                  {"i": {"dataset": item.id, "files": [None]}}, "variables.i.files.0", "zz-second.csv", CSV)


def _access_model(api, item):
    return api.gql("mutation($i: AccessModelInput!){ createAccessModel(accessModelInput:$i){ __typename "
                   "... on OperationInfo { messages { message } } } }",
                   {"i": {"dataset": item.id, "name": review.title(), "description": "zz-auto access model",
                          "type": "PUBLIC", "resources": []}})


def _block(api, item):
    return api.gql("mutation($i: UUID!){ addPublicationYoutubeBlock(publicationId:$i, youtubeUrl:\"https://www.youtube.com/watch?v=dQw4w9WgXcQ\")"
                   "{ success errors { nonFieldErrors } } }", {"i": item.id})


def _model_version(api, item):
    return api.gql("mutation($i: CreateAIModelVersionInput!){ createAiModelVersion(input:$i){ success errors { nonFieldErrors } } }",
                   {"i": {"modelId": int(item.id), "version": "2.0"}})


PARTS = {
    "dataset-metadata": ("dataset", _metadata),
    "dataset-file": ("dataset", _file),
    "dataset-access-model": ("dataset", _access_model),
    "prompt-file": ("prompt", _file),
    "usecase-datasets": ("usecase", _drop_datasets),
    "collaborative-datasets": ("collaborative", _drop_datasets),
    "publication-block": ("publication", _block),
    "aimodel-version": ("aimodel", _model_version),
}


@pytest.mark.parametrize("part", PARTS)
def test_api_func_012_parts_of_a_pending_item_are_frozen_for_the_editor(team, part):
    """The editor made the item, so neither creating it nor a dataset grant may get round the review."""
    editor, admin = team["editor"], team["admin"]
    kind, change = PARTS[part]
    with review.record(editor, admin, kind, ORG) as item:
        ok(review.submit(editor, item), f"submitting {kind} {item.id}")
        assert_refused(change(editor, item), f"editor changing {part} of pending {kind} {item.id}")
        ok(review.withdraw(editor, item), f"withdrawing {kind} {item.id}")
        # Control: the same call is fine once nothing is waiting, so the refusal came from the review.
        ok(change(editor, item), f"editor changing {part} of withdrawn {kind} {item.id}")


# ─── Publishing without the publish mutation ─────────────────────────────────

def _status_field(suffix):
    def attempt(api, item):
        return [api.gql("mutation($i: %sInputPartial!){ update%s(data:$i){ id } }" % (suffix, suffix),
                        {"i": {"id": item.id, "status": "PUBLISHED"}}, api._owner(item.org))]
    return attempt


def _image_status(api, item):
    return [api.gql("mutation($i: ResourceChartImageInputPartial!){ updateResourceChartImage(input:$i){ __typename } }",
                    {"i": {"id": item.id, "dataset": item.parent, "status": "PUBLISHED"}}, api._owner(item.org))]


def _model_in_two_steps(api, item):
    return [api.gql("mutation($i: UpdateAIModelInput!){ updateAiModel(input:$i){ success } }",
                    {"i": {"id": int(item.id), **fields}}, api._owner(item.org))
            for fields in ({"isPublic": True}, {"status": "APPROVED"}, {"status": "ACTIVE"})]


SIDE_DOORS = {
    "usecase": _status_field("UseCase"),
    "collaborative": _status_field("Collaborative"),
    "chartimage": _image_status,
    "aimodel": _model_in_two_steps,
}


@pytest.mark.parametrize("kind", SIDE_DOORS)
def test_api_func_012_editor_cannot_publish_through_an_update(team, parents, kind):
    """Whatever the update answers, the item must not be live afterwards."""
    editor, admin = team["editor"], team["admin"]
    parent = parents(admin, ORG, kind)
    with review.record(editor, admin, kind, ORG, parent) as item:
        for body in SIDE_DOORS[kind](editor, item):
            review.refusal(body)  # refused or ignored are both fine; a document the schema rejects proves nothing
        assert review.state(admin, item)[0] == "DRAFT", f"an editor published {kind} {item.id} through its update"


# ─── Drafts linked inside their own organization ─────────────────────────────

@pytest.mark.parametrize("kind,noun", [("publication", "resource"), ("event", "event")])
def test_api_func_012_own_organization_draft_can_be_linked(team, anon_graphql_client, kind, noun):
    """An editor cannot publish it first any more, so the draft links, and only members see it until it is live."""
    editor, admin = team["editor"], team["admin"]
    field = links.LINKS[kind][0]

    def public_ids(host):
        body = pub.gql(anon_graphql_client, "query($id: ID!){ collaborative(pk: $id){ %s { id } } }" % field,
                       {"id": host.id})
        return links.ids(ok(body, f"reading collaborative {host.id} anonymously")[field])

    with review.record(editor, admin, "collaborative", ORG) as host, \
            review.record(editor, admin, kind, ORG) as item, \
            review.record(editor, editor, kind, None, complete=False) as personal:
        body = editor.gql(links.link_mutation(kind), {"c": host.id, "r": personal.id})
        messages = [e.get("message") for e in body.get("errors") or []]
        assert messages == [f"Only a published {noun} can be linked."], f"a draft from outside {ORG} was linked: {body}"

        links.connect(editor, host.id, kind, item.id)
        seen = links.ids(links.read(editor, host.id, "%s { id }" % field)[field])
        assert seen == [str(item.id)], f"a member does not see the linked draft {kind}: {seen}"

        ok(review.publish(admin, host), f"publishing collaborative {host.id}")
        assert public_ids(host) == [], f"draft {kind} {item.id} shows on the public collaborative"
        ok(review.publish(admin, item), f"publishing {kind} {item.id}")
        assert public_ids(host) == [str(item.id)], f"published {kind} {item.id} is missing from the public collaborative"


# ─── Items outside any organization ──────────────────────────────────────────

@pytest.mark.parametrize("kind", list(review.KINDS))
def test_api_func_012_individual_item_publishes_directly(team, parents, kind):
    person = team["editor"]
    parent = parents(person, None, kind)
    with review.record(person, person, kind, None, parent) as item:
        what = f"individual {kind} {item.id}"
        assert review.access(person, item)["canPublish"] is True, f"{what}: its owner cannot publish"
        assert_refused(review.submit(person, item), f"submitting {what}", permission=False, top_level=True)
        ok(review.publish(person, item), f"publishing {what}")
        assert review.state(person, item)[0] == "PUBLISHED"
        ok(review.publish(person, item, on=False), f"unpublishing {what}")
        assert review.state(person, item)[0] == "DRAFT"
