# tests/consumer/smoke/test_con_aimodel_rich_text_sanitization.py
#
# DataSpaceFrontend commit 469aa2c7: the AI model About section renders its
# description through RichTextRenderer/sanitizeRichText, so markup the editor
# cannot produce never reaches the DOM. A throwaway public model carries a
# fixed mix of kept and unsafe markup; the public page is read back.

import os
import uuid

import pytest

from pages.consumer.route_x_rich_text_page import RichTextPage
from tests.api.aimodel_files import account, data, ok, unique_name

pytestmark = [pytest.mark.smoke]

ORG = "test_org_4"
UPDATE = ("mutation($i: UpdateAIModelInput!){ updateAiModel(input:$i){ "
          "success errors { nonFieldErrors } data { id } } }")
READ = "query($m: Int!){ getAiModel(modelId:$m){ id description urlSlug } }"

MARKER = uuid.uuid4().hex[:8]
GLOBAL = f"__qa_{MARKER}__"
DESCRIPTION_HTML = (
    f"<p>qa-{MARKER} safe <b>bold</b> and <i>italic</i> text.</p>"
    f"<script>window.{GLOBAL} = 1;</script>"
    f'<img src="x" onerror="window.{GLOBAL} = 1">'
    f'<a href="javascript:window.{GLOBAL}=1" id="qa-{MARKER}-link">click</a>'
)


@pytest.fixture(scope="module")
def sanitized_model():
    owner = account(4)
    model = int(owner.create_draft("aimodel", unique_name(), ORG))
    try:
        slug = owner.org_slug(ORG)
        ok(owner.gql(UPDATE, {"i": {"id": model, "description": DESCRIPTION_HTML, "isPublic": True, "status": "ACTIVE"}}, slug),
           "updateAiModel", f"model {model}")
        stored = data(owner.gql(READ, {"m": model}), "getAiModel", f"model {model}")
        if not all(p in (stored["description"] or "") for p in ("<script", "onerror", "javascript:")):
            pytest.skip(f"the backend now strips the unsafe markup itself ({stored['description']!r})")
        yield stored["urlSlug"] or str(model)
    finally:
        err = owner.delete("aimodel", model, ORG)
        assert not err, f"zz-auto model {model} was not deleted: {err}"


@pytest.fixture
def page(driver):
    return RichTextPage(driver, timeout=30)


@pytest.fixture
def about(sanitized_model, page):
    base_url = os.getenv("HOME_URL_DEV", "https://dev.civicdataspace.in")
    return page.aimodel_about_html(base_url, sanitized_model), page


def test_about_keeps_formatting_the_editor_can_produce(about):
    html, _ = about
    assert f"qa-{MARKER} safe" in html and "<b>bold</b>" in html and "<i>italic</i>" in html, html


def test_about_strips_unsafe_markup(about):
    html = about[0].lower()
    assert "<script" not in html and "onerror" not in html and "javascript:" not in html, html


def test_about_runs_no_injected_script(about):
    _, page = about
    assert not page.global_set(GLOBAL), f"injected script ran on the AI model page ({GLOBAL})"
