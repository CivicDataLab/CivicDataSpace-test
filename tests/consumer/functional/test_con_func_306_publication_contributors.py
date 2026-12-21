# tests/consumer/functional/test_con_func_306_publication_contributors.py
#
# DataSpaceFrontend#577: the public page lists linked contributors, so a
# publication with only the old `authors` names showed no authors.
# DataSpaceBackend#384 fixed it at the source: `authors` is gone from the API and
# publishing needs a linked contributor. So: a contributor is listed and cited,
# and a publication with no contributor cannot go public.

import uuid

import pytest

from pages.consumer.published_item_page import PublishedItemPage
from tests.api import publications as pub
from tests.api.publications import gql
from tests.consumer.functional.conftest import _ok

pytestmark = [pytest.mark.functional]


def _draft(client, tail, with_contributor):
    fields = pub.complete_fields(client)
    if not with_contributor:
        fields.pop("contributorIds")
    title = f"[qa-matrix] authors {tail}"
    created = pub.create(
        client, **{**fields, "title": title}, license="CC_BY_4_0_ATTRIBUTION",
        externalSourceLink=f"https://example.org/qa-matrix/{tail}",
    )
    assert pub.add_file(client, created["id"], f"qa-matrix-{tail}.pdf", pub.PDF_BYTES)["success"]
    return created["id"], title


@pytest.fixture(scope="module")
def case(graphql_client):
    tail = uuid.uuid4().hex[:6]
    me = _ok(gql(graphql_client, "{ me { id fullName } }"), "me")
    pub_id, title = _draft(graphql_client, tail, with_contributor=True)
    try:
        published = pub.publish(graphql_client, pub_id)
        assert published["success"], published["errors"]
        yield {"id": pub_id, "title": title, "authors": [me["fullName"]], "kind": "contributor"}
    finally:
        pub.unpublish(graphql_client, pub_id)
        pub.delete(graphql_client, pub_id)


def test_con_func_306b_publishing_without_a_contributor_is_refused(graphql_client):
    pub_id, _ = _draft(graphql_client, uuid.uuid4().hex[:6], with_contributor=False)
    try:
        published = pub.publish(graphql_client, pub_id)
        assert not published["success"], "a publication with no linked contributor was published (DataSpaceBackend#384)"
    finally:
        pub.unpublish(graphql_client, pub_id)
        pub.delete(graphql_client, pub_id)


def test_con_func_306_publication_authors_are_listed_and_cited(driver, base_url, case):
    text = PublishedItemPage(driver).open_detail(base_url, "publication", case["id"], case["title"]).text()
    where = f"{base_url}/publications/{case['id']} ({case['kind']})"
    body, citation = text.split("Cite this", 1) if "Cite this" in text else (text, "")
    for name in case["authors"]:
        assert name in body, f"author {name!r} missing from the page {where}"
        assert name in citation, f"author {name!r} missing from the citation on {where}"
