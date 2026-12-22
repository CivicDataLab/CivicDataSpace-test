# tests/consumer/smoke/test_con_collaborative_rich_text_sanitization.py
#
# DataSpaceFrontend commit 469aa2c7: the collaborative About section renders its
# summary through RichTextRenderer/sanitizeRichText, so markup the editor cannot
# produce never reaches the DOM. A throwaway published collaborative carries a
# fixed mix of kept and unsafe markup; the public page is read back.

import os
import uuid

import pytest

from pages.consumer.route_x_rich_text_page import RichTextPage
from tests.api.publications import gql
from tests.api.publish_ready import make_collaborative_publishable

pytestmark = [pytest.mark.smoke, pytest.mark.xdist_group("public-listings")]

ADD = "mutation{ addCollaborative { ... on TypeCollaborative { id } ... on OperationInfo { messages { message } } } }"
UPDATE = "mutation($d: CollaborativeInputPartial!){ updateCollaborative(data:$d){ id } }"
READ = "query($pk: ID!){ collaborative(pk:$pk){ slug summary } }"
PUBLISH = "mutation($i: String!){ publishCollaborative(collaborativeId:$i){ ... on TypeCollaborative { status } ... on OperationInfo { messages { message } } } }"
UNPUBLISH = "mutation($i: String!){ unpublishCollaborative(collaborativeId:$i){ ... on TypeCollaborative { status } ... on OperationInfo { messages { message } } } }"
DELETE = "mutation($i: String!){ deleteCollaborative(collaborativeId:$i) }"

MARKER = uuid.uuid4().hex[:8]
GLOBAL = f"__qa_{MARKER}__"
SUMMARY_HTML = (
    f"<p>qa-{MARKER} safe <b>bold</b> and <i>italic</i> text.</p>"
    f"<script>window.{GLOBAL} = 1;</script>"
    f'<img src="x" onerror="window.{GLOBAL} = 1">'
    f'<a href="javascript:window.{GLOBAL}=1" id="qa-{MARKER}-link">click</a>'
)


@pytest.fixture(scope="module")
def sanitized_collaborative(graphql_client):
    body = gql(graphql_client, ADD)
    assert not body.get("errors"), body
    cid = body["data"]["addCollaborative"]["id"]
    published = False
    try:
        make_collaborative_publishable(graphql_client, cid)
        body = gql(graphql_client, UPDATE, {"d": {"id": cid, "title": f"zz-auto rich text {MARKER}", "summary": SUMMARY_HTML}})
        assert not body.get("errors"), body
        stored = gql(graphql_client, READ, {"pk": cid})["data"]["collaborative"]
        if not all(p in (stored["summary"] or "") for p in ("<script", "onerror", "javascript:")):
            pytest.skip(f"the backend now strips the unsafe markup itself ({stored['summary']!r})")
        body = gql(graphql_client, PUBLISH, {"i": cid})
        assert not body.get("errors") and body["data"]["publishCollaborative"].get("status") == "PUBLISHED", body
        published = True
        yield stored["slug"]
    finally:
        # Unpublish first: deleting a published collaborative leaves it in the cached public
        # listing (DataSpaceBackend#396), which fails the listing tests.
        unpublished = gql(graphql_client, UNPUBLISH, {"i": cid}) if published else None
        gql(graphql_client, DELETE, {"i": cid})
        assert not published or ((unpublished.get("data") or {}).get("unpublishCollaborative") or {}).get("status") == "DRAFT", f"could not unpublish collaborative {cid}: {unpublished}"


@pytest.fixture
def page(driver):
    return RichTextPage(driver, timeout=30)


@pytest.fixture
def about(sanitized_collaborative, page):
    base_url = os.getenv("HOME_URL_DEV", "https://dev.civicdataspace.in")
    html = page.collaborative_about_html(base_url, sanitized_collaborative)
    return html, page


def test_about_keeps_formatting_the_editor_can_produce(about):
    html, _ = about
    assert f"qa-{MARKER} safe" in html and "<b>bold</b>" in html and "<i>italic</i>" in html, html


def test_about_strips_unsafe_markup(about):
    html = about[0].lower()
    assert "<script" not in html and "onerror" not in html and "javascript:" not in html, html


def test_about_runs_no_injected_script(about):
    _, page = about
    assert not page.global_set(GLOBAL), f"injected script ran on the collaborative page ({GLOBAL})"
