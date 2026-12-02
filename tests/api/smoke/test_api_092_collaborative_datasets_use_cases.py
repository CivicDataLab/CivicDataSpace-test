# tests/api/smoke/test_api_092_collaborative_datasets_use_cases.py
#
# Datasets and use cases linked to a collaborative: addDatasetToCollaborative,
# removeDatasetFromCollaborative, addUsecaseToCollaborative,
# removeUsecaseFromCollaborative and updateCollaborativeUseCases, read back
# through `collaborative` and `datasetByCollaborative`. The link targets are
# draft datasets and use cases this module creates.
#
# A signed-in user with no role in the collaborative's organization, or a
# caller with no account, is refused and the links stay as they were; nor can
# the outsider list the draft's datasets. Setup in tests/api/collaborative_links.py.

from contextlib import ExitStack
from functools import partial

import pytest

from tests.api import collaborative_links as links
from tests.api.publications import gql

pytestmark = [pytest.mark.api, pytest.mark.smoke]

LINKS = "datasets { id } useCases { id }"
PAYLOAD = "__typename ... on TypeCollaborative { id } ... on OperationInfo { messages { message } }"
ADD_DATASET = ("mutation($c: String!, $d: UUID!){ addDatasetToCollaborative(collaborativeId: $c, datasetId: $d){ %s } }"
               % PAYLOAD)
REMOVE_DATASET = ("mutation($c: String!, $d: UUID!){ removeDatasetFromCollaborative(collaborativeId: $c, datasetId: $d)"
                  "{ %s } }" % PAYLOAD)
ADD_USE_CASE = ("mutation($c: String!, $u: String!){ addUsecaseToCollaborative(collaborativeId: $c, usecaseId: $u)"
                "{ %s } }" % PAYLOAD)
REMOVE_USE_CASE = ("mutation($c: String!, $u: String!){ removeUsecaseFromCollaborative(collaborativeId: $c, "
                   "usecaseId: $u){ %s } }" % PAYLOAD)
UPDATE_USE_CASES = ("mutation($c: String!, $u: [String!]!){ updateCollaborativeUseCases(collaborativeId: $c, "
                    "useCaseIds: $u){ %s } }" % PAYLOAD)
DATASETS_BY = "query($c: String!){ datasetByCollaborative(collaborativeId: $c){ id } }"


@pytest.fixture(scope="module")
def owner():
    return links.account(links.OWNER)


@pytest.fixture(scope="module")
def outsider(owner):
    return links.outsider(owner)


@pytest.fixture(scope="module")
def targets(owner):
    """Two draft datasets and two draft use cases of the owner, to link."""
    with ExitStack() as stack:
        yield {kind: [stack.enter_context(links.draft(owner, kind)) for _ in range(2)]
               for kind in ("dataset", "usecase")}


@pytest.fixture
def collaborative(owner):
    with links.collaborative(owner) as collaborative_id:
        yield collaborative_id


def _linked(owner, collaborative_id):
    data = links.read(owner, collaborative_id, LINKS)
    body = owner.gql(DATASETS_BY, {"c": collaborative_id})
    assert not body.get("errors"), f"datasetByCollaborative({collaborative_id}) failed: {body['errors']}"
    return {"datasets": links.ids(data["datasets"]), "useCases": links.ids(data["useCases"]),
            "datasetByCollaborative": links.ids(body["data"]["datasetByCollaborative"])}


def test_api_092_dataset_is_linked_and_unlinked(owner, targets, collaborative):
    dataset = targets["dataset"][0]
    links.changed(owner, ADD_DATASET, {"c": collaborative, "d": dataset})
    linked = _linked(owner, collaborative)
    assert linked == {"datasets": [dataset], "useCases": [], "datasetByCollaborative": [dataset]}, (
        f"dataset {dataset} added to collaborative {collaborative} does not read back: {linked}")

    links.changed(owner, REMOVE_DATASET, {"c": collaborative, "d": dataset})
    linked = _linked(owner, collaborative)
    assert linked == {"datasets": [], "useCases": [], "datasetByCollaborative": []}, (
        f"dataset {dataset} removed from collaborative {collaborative} is still linked: {linked}")


def test_api_092_use_case_is_linked_and_unlinked(owner, targets, collaborative):
    use_case = targets["usecase"][0]
    links.changed(owner, ADD_USE_CASE, {"c": collaborative, "u": use_case})
    linked = _linked(owner, collaborative)
    assert linked["useCases"] == [use_case] and linked["datasets"] == [], (
        f"use case {use_case} added to collaborative {collaborative} does not read back: {linked}")

    links.changed(owner, REMOVE_USE_CASE, {"c": collaborative, "u": use_case})
    linked = _linked(owner, collaborative)
    assert linked["useCases"] == [], f"use case {use_case} removed from collaborative {collaborative} is still linked"


def test_api_092_update_use_cases_replaces_the_list(owner, targets, collaborative):
    first, second = targets["usecase"]
    links.changed(owner, UPDATE_USE_CASES, {"c": collaborative, "u": [first, second]})
    linked = _linked(owner, collaborative)["useCases"]
    assert linked == sorted([first, second]), (
        f"collaborative {collaborative} should list use cases {first} and {second}, lists {linked}")

    links.changed(owner, UPDATE_USE_CASES, {"c": collaborative, "u": [second]})
    linked = _linked(owner, collaborative)["useCases"]
    assert linked == [second], (
        f"updating collaborative {collaborative} to use case {second} alone left {linked}: {first} was not dropped")


@pytest.fixture(scope="module")
def seeded(owner, targets):
    """A collaborative linked to the first dataset and the first use case."""
    with links.collaborative(owner) as collaborative_id:
        links.changed(owner, ADD_DATASET, {"c": collaborative_id, "d": targets["dataset"][0]})
        links.changed(owner, ADD_USE_CASE, {"c": collaborative_id, "u": targets["usecase"][0]})
        yield collaborative_id, _linked(owner, collaborative_id)


# Each attempt would visibly change the seeded links if it got through.
ATTEMPTS = {
    "add-dataset": (ADD_DATASET, lambda t: {"d": t["dataset"][1]}),
    "remove-dataset": (REMOVE_DATASET, lambda t: {"d": t["dataset"][0]}),
    "add-use-case": (ADD_USE_CASE, lambda t: {"u": t["usecase"][1]}),
    "remove-use-case": (REMOVE_USE_CASE, lambda t: {"u": t["usecase"][0]}),
    "update-use-cases": (UPDATE_USE_CASES, lambda t: {"u": []}),
}


@pytest.mark.parametrize("caller,attempt", [("outsider", a) for a in ATTEMPTS] + [("anonymous", "add-dataset")])
def test_api_092_caller_without_rights_cannot_change_links(
        owner, outsider, anon_graphql_client, targets, seeded, caller, attempt):
    collaborative_id, before = seeded
    send = outsider.gql if caller == "outsider" else partial(gql, anon_graphql_client)
    query, variables = ATTEMPTS[attempt]
    body = send(query, {"c": collaborative_id, **variables(targets)})
    links.assert_refused(body, f"{attempt} on collaborative {collaborative_id} by the {caller}")
    after = _linked(owner, collaborative_id)
    assert after == before, f"the {caller}'s refused {attempt} changed collaborative {collaborative_id}: {before} -> {after}"


def test_api_092_outsider_cannot_list_a_draft_collaboratives_datasets(outsider, seeded):
    collaborative_id, before = seeded
    assert before["datasetByCollaborative"], f"seeded collaborative {collaborative_id} has no dataset to hide"
    body = outsider.gql(DATASETS_BY, {"c": collaborative_id})
    assert not body.get("errors") and body["data"]["datasetByCollaborative"] == [], (
        f"an outsider listed the datasets of draft collaborative {collaborative_id}: {body}")
