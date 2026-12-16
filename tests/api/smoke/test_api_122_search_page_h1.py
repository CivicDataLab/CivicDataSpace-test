# tests/api/smoke/test_api_122_search_page_h1.py
#
# Pending: covers open CivicDataLab/DataSpaceFrontend#583 (head `218cf8ef`),
# "Fix wizard focus, improve card alt text, and update sitemaps": the unified
# /search page gets a visually-hidden <h1>Search all resources</h1> (it
# previously had none — the page's only heading-level text came from its
# listing cards).
#
# /search is server-rendered with `export const dynamic = 'force-dynamic'`
# and the new heading sits directly in app/[locale]/(user)/search/page.tsx
# (not inside the client-hydrated listing component), so it shows up in the
# raw SSR HTML — no browser needed, a plain GET proves it either way.
#
# Confirmed live against dev (2026-12-16, pre-merge): GET /search has zero
# <h1> elements today. This is the red baseline; pending_pr skips this test
# until #583 merges, so CI only ever runs it once the page actually has one.

import re

import pytest

pytestmark = [pytest.mark.api, pytest.mark.smoke, pytest.mark.pending_pr("DataSpaceFrontend#583")]

EXPECTED_H1_TEXT = "Search all resources"


def test_search_page_has_one_hidden_h1(dev_frontend_client):
    resp = dev_frontend_client.get("/search")
    assert resp.status_code == 200, f"GET /search failed ({resp.status_code}): {resp.text[:300]}"

    h1s = re.findall(r"<h1\b[^>]*>(.*?)</h1>", resp.text, flags=re.IGNORECASE | re.DOTALL)
    assert len(h1s) == 1, f"/search has {len(h1s)} <h1> element(s), expected exactly 1: {h1s}"

    text = re.sub(r"<[^>]+>", "", h1s[0]).strip()
    assert text == EXPECTED_H1_TEXT, f"/search <h1> text is {text!r}, expected {EXPECTED_H1_TEXT!r}"
