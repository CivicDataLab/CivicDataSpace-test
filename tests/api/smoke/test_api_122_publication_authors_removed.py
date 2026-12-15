# tests/api/smoke/test_api_122_publication_authors_removed.py
#
# Covers DataSpaceBackend#384 ("stop accepting plain-text publication
# authors"): CreatePublicationInput/UpdatePublicationInput drop `authors`
# in favour of `contributorIds`, and publishing now requires a linked
# contributor instead of a saved name.
#
# The actual write-side behaviour (createPublication/updatePublication/
# publishPublication) is auth-gated. This is a cloud run with no test
# credentials, so none of that can be executed here — see the PR body for
# what a human needs to run to confirm it.
#
# What CAN be proven without auth: the public GraphQL schema itself
# changed, and GraphQL validates a mutation's input shape against the
# schema before any resolver (and so before any auth check) runs.
# Introspection, and a syntactically-invalid-input probe, are both
# unauthenticated and reflect the live schema — a genuine (if partial)
# red/green proof, not a placeholder:
#   - dev (post-#384):  CreatePublicationInput has no `authors` field.
#   - prod (pre-#384):  CreatePublicationInput still has it (verified
#     2026-12-15 via `api.datakeep.civicdays.in` introspection — this is
#     the parent-commit "red" run, see skill §6).
#
# `readonly` + `deployed_pr`: runs in the prod gate once prod serves #384,
# and skips there until then (prod's schema still has `authors`).
#
# IMPORTANT, found while writing this: the shared `tests/api/publications.py`
# helper is now broken by this same change — see the PR body. This file
# does not depend on that helper for exactly that reason.

import pytest

pytestmark = [pytest.mark.api, pytest.mark.readonly, pytest.mark.deployed_pr("DataSpaceBackend#384")]


def _input_fields(anon_graphql_client, type_name):
    data = anon_graphql_client.query(
        '{ __type(name: "%s") { name inputFields { name } } }' % type_name
    )
    return data["__type"]


@pytest.mark.smoke
def test_publication_inputs_have_contributor_ids_not_authors(anon_graphql_client):
    """CreatePublicationInput and UpdatePublicationInput both dropped `authors`
    for `contributorIds` (DataSpaceBackend#384)."""
    for type_name in ("CreatePublicationInput", "UpdatePublicationInput"):
        type_info = _input_fields(anon_graphql_client, type_name)
        assert type_info, f"{type_name} is missing from the schema"
        field_names = {f["name"] for f in type_info["inputFields"]}
        assert "contributorIds" in field_names, (
            f"{type_name} is missing contributorIds — got: {sorted(field_names)}"
        )
        assert "authors" not in field_names, (
            f"{type_name} still accepts plain-text authors — got: {sorted(field_names)}"
        )


@pytest.mark.regression
def test_sending_authors_to_create_publication_fails_schema_validation(anon_graphql_client):
    """A client that still sends `authors` (the pre-#384 shape) is refused at
    GraphQL validation, before any resolver or auth check runs — so this is
    provable without logging in. This is also the exact mutation shape the
    (now-fixed) `tests/api/publications.py::create()` helper sent by default."""
    with pytest.raises(AssertionError, match="authors.*not defined by type.*CreatePublicationInput"):
        anon_graphql_client.query(
            "mutation($i: CreatePublicationInput!){ createPublication(input:$i){ success } }",
            {"i": {"title": "x", "authors": []}},
        )


@pytest.mark.functional
def test_publication_authors_field_still_readable_but_deprecated(anon_graphql_client):
    """TypePublication.authors stays on the schema (old saved names still
    read back, e.g. the SDK's publications.get_by_id), but is now marked
    deprecated so new clients don't build on it."""
    data = anon_graphql_client.query(
        '{ __type(name: "TypePublication") { fields(includeDeprecated: true) '
        "{ name isDeprecated deprecationReason } } }"
    )
    fields_by_name = {f["name"]: f for f in data["__type"]["fields"]}
    assert "authors" in fields_by_name, "TypePublication.authors was removed, not just deprecated"
    assert fields_by_name["authors"]["isDeprecated"] is True, (
        "TypePublication.authors is still live, not deprecated"
    )
