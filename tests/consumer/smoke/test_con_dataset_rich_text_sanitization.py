# tests/consumer/smoke/test_con_dataset_rich_text_sanitization.py
#
# DataSpaceFrontend commit 469aa2c7: the dataset page's "About this dataset"
# (Metadata tab) renders the description through RichTextRenderer/sanitizeRichText.
# A throwaway published dataset carries a fixed mix of kept and unsafe markup;
# the public page is read back.

import os
import uuid

import pytest

from pages.consumer.route_x_rich_text_page import RichTextPage
from tests.api.publications import gql
from tests.api.publish_ready import make_dataset_publishable

pytestmark = [pytest.mark.smoke, pytest.mark.xdist_group("public-listings")]

ADD = "mutation{ addDataset(createInput:{datasetType: DATA}){ success data { id } } }"
RENAME = "mutation($i: UpdateDatasetInput!){ updateDataset(updateDatasetInput:$i){ __typename } }"
SET_DESC = "mutation($i: UpdateMetadataInput!){ addUpdateDatasetMetadata(updateMetadataInput:$i){ success data { description } } }"
PUBLISH = "mutation($id: UUID!){ publishDataset(datasetId:$id){ ... on TypeDataset { status } ... on OperationInfo { messages { message } } } }"
UNPUBLISH = "mutation($id: UUID!){ unPublishDataset(datasetId:$id){ ... on TypeDataset { status } ... on OperationInfo { messages { message } } } }"
DELETE = "mutation($id: UUID!){ deleteDataset(datasetId:$id) }"

MARKER = uuid.uuid4().hex[:8]
GLOBAL = f"__qa_{MARKER}__"
DESCRIPTION_HTML = (
    f"<p>qa-{MARKER} safe <b>bold</b> and <i>italic</i> text.</p>"
    f"<script>window.{GLOBAL} = 1;</script>"
    f'<img src="x" onerror="window.{GLOBAL} = 1">'
    f'<a href="javascript:window.{GLOBAL}=1" id="qa-{MARKER}-link">click</a>'
)


@pytest.fixture(scope="module")
def sanitized_dataset(graphql_client):
    body = gql(graphql_client, ADD)
    assert not body.get("errors") and body["data"]["addDataset"]["success"], body
    did = body["data"]["addDataset"]["data"]["id"]
    published = False
    try:
        body = gql(graphql_client, RENAME, {"i": {"dataset": did, "title": f"zz-auto rich text {MARKER}"}})
        assert not body.get("errors"), body
        make_dataset_publishable(graphql_client, did, tags=("zz-auto",))
        body = gql(graphql_client, SET_DESC, {"i": {"dataset": did, "metadata": [], "description": DESCRIPTION_HTML,
                                                    "tags": ["zz-auto"]}})
        assert not body.get("errors"), body
        stored = body["data"]["addUpdateDatasetMetadata"]["data"]["description"] or ""
        if not all(p in stored for p in ("<script", "onerror", "javascript:")):
            pytest.skip(f"the backend now strips the unsafe markup itself ({stored!r})")
        body = gql(graphql_client, PUBLISH, {"id": did})
        assert not body.get("errors") and body["data"]["publishDataset"].get("status") == "PUBLISHED", body
        published = True
        yield did
    finally:
        # Unpublish first: deleting a published dataset leaves it in the cached public
        # listing (DataSpaceBackend#396), which fails the listing tests.
        unpublished = gql(graphql_client, UNPUBLISH, {"id": did}) if published else None
        gql(graphql_client, DELETE, {"id": did})
        assert not published or ((unpublished.get("data") or {}).get("unPublishDataset") or {}).get("status") == "DRAFT", f"could not unpublish dataset {did}: {unpublished}"


@pytest.fixture
def page(driver):
    return RichTextPage(driver, timeout=30)


@pytest.fixture
def about(sanitized_dataset, page):
    base_url = os.getenv("HOME_URL_DEV", "https://dev.civicdataspace.in")
    return page.dataset_about_html(base_url, sanitized_dataset), page


def test_description_keeps_formatting_the_editor_can_produce(about):
    html, _ = about
    assert f"qa-{MARKER} safe" in html and "<b>bold</b>" in html and "<i>italic</i>" in html, html


def test_description_strips_unsafe_markup(about):
    html = about[0].lower()
    assert "<script" not in html and "onerror" not in html and "javascript:" not in html, html


def test_description_runs_no_injected_script(about):
    _, page = about
    assert not page.global_set(GLOBAL), f"injected script ran on the dataset page ({GLOBAL})"
