# tests/api/smoke/test_api_198_review_helpers.py
#
# The helpers the review tests rest on (tests/api/review.py and the deployed_pr
# gate), checked without a backend: each must fail on the answer that would let
# a review test pass for the wrong reason.

import pytest

import conftest
from tests.api import review

pytestmark = [pytest.mark.api, pytest.mark.smoke]

PERMISSION = "You don't have permission to publish or unpublish this."


def _error(message, path=("publishDataset",)):
    error = {"message": message, **({"path": list(path)} if path else {})}
    return {"data": None, "errors": [error]}


@pytest.mark.parametrize("body,reason", [
    ({"data": {"publishDataset": {"__typename": "TypeDataset", "status": "PUBLISHED"}}}, None),
    ({"data": {"publishResourceChart": True}}, None),
    ({"data": {"publishReviews": []}}, None),
    (_error(PERMISSION), PERMISSION),
    ({"data": {"publishEvent": {"success": False, "errors": {"nonFieldErrors": [PERMISSION]}}}}, PERMISSION),
    ({"data": {"publishDataset": {"messages": [{"message": PERMISSION}]}}}, PERMISSION),
    ({"data": {"publishResourceChart": False}}, "returned false"),
], ids=["published", "true", "empty-list", "error", "success-false", "operation-info", "false"])
def test_refusal_reads_every_shape_the_api_answers_with(body, reason):
    assert review.refusal(body) == reason


def test_a_rejected_document_is_not_a_refusal():
    with pytest.raises(AssertionError, match="request itself is invalid"):
        review.refusal(_error("Cannot query field 'submitForReview' on type 'Mutation'.", path=None))


@pytest.mark.parametrize("body,options,complaint", [
    ({"data": {"publishResourceChart": True}}, {}, "was not refused"),
    (_error("UseCase with ID 4 is not in draft status."), {}, "for another reason"),
    ({"data": {"publishEvent": {"success": False, "errors": {"nonFieldErrors": [PERMISSION]}}}},
     {"top_level": True}, "refused as data"),
], ids=["went-through", "other-reason", "not-top-level"])
def test_assert_refused_fails(body, options, complaint):
    with pytest.raises(AssertionError, match=complaint):
        review.assert_refused(body, "publishing", **options)


def test_assert_refused_passes_a_permission_refusal():
    review.assert_refused(_error(PERMISSION), "publishing", top_level=True)
    review.assert_refused(_error("Cannot publish yet: add a tag."), "submitting", permission=False)


class _Schema:
    def __init__(self, body):
        self.body = body

    def gql(self, query):
        return self.body


def test_review_flow_is_live_only_when_the_schema_has_it():
    assert review.review_flow_live(_Schema({"data": {"__type": {"name": "ReviewItemType"}}})) is True
    assert review.review_flow_live(_Schema({"data": {"__type": None}})) is False
    with pytest.raises(AssertionError):  # never guess "not deployed" from a failed question
        review.review_flow_live(_Schema(_error("boom", path=None)))


class _Item:
    nodeid = "tests/x.py::test_x"

    def __init__(self, *marks):
        self.marks = [m.mark for m in marks]

    def iter_markers(self, name):
        return (m for m in self.marks if m.name == name)

    def get_closest_marker(self, name):
        return next(self.iter_markers(name), None)

    def add_marker(self, mark):
        self.marks.append(mark.mark)  # as pytest's own add_marker does


def test_every_deployed_pr_marker_is_checked(monkeypatch):
    monkeypatch.setattr(conftest, "_deployed_pr_state",
                        lambda ref, url, site=None: "frontend not deployed" if ref == "Fe#2" else None)
    item = _Item(pytest.mark.deployed_pr("Be#1"), pytest.mark.deployed_pr("Fe#2", site="HOME_URL_DEV"))
    conftest.pytest_collection_modifyitems(None, [item])
    assert [m.kwargs["reason"] for m in item.iter_markers("skip")] == ["frontend not deployed"]
