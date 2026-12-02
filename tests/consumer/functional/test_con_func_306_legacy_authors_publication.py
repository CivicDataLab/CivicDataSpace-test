# tests/consumer/functional/test_con_func_306_legacy_authors_publication.py
#
# DataSpaceFrontend#577: a publication saved with only the old `authors` names
# (no contributor users) must still list them on its public page and in its
# citation. The control publication has a contributor user, so a broken locator
# cannot be the reason the legacy one fails.

import uuid

import pytest

from pages.consumer.published_item_page import PublishedItemPage
from tests.api import publications as pub
from tests.api.publications import gql
from tests.consumer.functional.conftest import _ok

pytestmark = [pytest.mark.functional]


@pytest.fixture(scope="module", params=["legacy", "control"])
def case(request, graphql_client):
    lookups = _ok(gql(graphql_client, "{ resourceTypes { id name } activeSectors(pagination: {limit: 1}) { id name } geographies { id name } }"))
    if not lookups["resourceTypes"]:
        pytest.skip("no active resource types on this backend, so nothing can be published (DataSpaceBackend#217)")
    tail = uuid.uuid4().hex[:6]
    me = _ok(gql(graphql_client, "{ me { id fullName } }"), "me")
    legacy = request.param == "legacy"
    authors = [f"Zzauthor Alpha{tail}", f"Zzauthor Beta{tail}"] if legacy else [me["fullName"]]
    fields = {} if legacy else {"contributorIds": [me["id"]]}
    title = f"[qa-matrix] authors {request.param} {tail}"
    created = pub.create(
        graphql_client, title=title, description=f"qa-matrix authors description {tail}", authors=authors,
        publicationDate="2024-03-05", license="CC_BY_4_0_ATTRIBUTION", externalSourceLink=f"https://example.org/qa-matrix/{tail}",
        resourceTypeId=lookups["resourceTypes"][0]["id"], sectorIds=[lookups["activeSectors"][0]["id"]],
        geographyIds=[int(lookups["geographies"][0]["id"])], **fields,
    )
    try:
        assert pub.add_file(graphql_client, created["id"], f"qa-matrix-{tail}.pdf", pub.PDF_BYTES)["success"]
        published = pub.publish(graphql_client, created["id"])
        assert published["success"], published["errors"]
        yield {"id": created["id"], "title": title, "authors": authors, "kind": request.param}
    finally:
        pub.unpublish(graphql_client, created["id"])
        pub.delete(graphql_client, created["id"])


def test_con_func_306_publication_authors_are_listed_and_cited(driver, base_url, case):
    text = PublishedItemPage(driver).open_detail(base_url, "publication", case["id"], case["title"]).text()
    where = f"{base_url}/publications/{case['id']} ({case['kind']})"
    body, citation = text.split("Cite this", 1) if "Cite this" in text else (text, "")
    for name in case["authors"]:
        assert name in body, f"author {name!r} missing from the page {where}"
        assert name in citation, f"author {name!r} missing from the citation on {where}"
