"""Linking a record into a collaborative requires being able to see that record."""

import pytest

from tests.api import collaborative_links as links

ADD = {
    "usecase": ("mutation($c: String!, $r: String!){ addUsecaseToCollaborative(collaborativeId: $c, usecaseId: $r)"
                "{ __typename } }", "useCases"),
    "dataset": ("mutation($c: String!, $r: UUID!){ addDatasetToCollaborative(collaborativeId: $c, datasetId: $r)"
                "{ __typename } }", "datasets"),
}


@pytest.mark.parametrize("kind", list(ADD))
def test_cannot_link_another_users_draft_into_own_collaborative(kind):
    owner, other = links.account(links.OWNER), links.account(links.OUTSIDER)
    query, field = ADD[kind]
    with links.draft(owner, kind) as victim, links.draft(other, "collaborative") as mine:
        hidden = other.gql("query($id: ID!){ useCase(pk: $id){ id } }" if kind == "usecase"
                           else "query($id: UUID){ getDataset(datasetId: $id){ id } }", {"id": victim})
        body = other.gql(query, {"c": mine, "r": victim})
        linked = links.read(other, mine, "%s { id title status }" % field)[field]
        assert not linked and body.get("errors"), (
            f"account {links.OUTSIDER} linked account {links.OWNER}'s draft {kind} {victim} into its own "
            f"collaborative {mine} and reads it back: {linked} (direct read answered: {hidden})")
