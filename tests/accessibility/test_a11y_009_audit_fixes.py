"""
Regression checks for the accessibility audit fixes (DataSpace#186,
DataSpaceFrontend#469): nav/footer markup that used to be wrong.

WCAG 2.1: 1.3.1, 2.4.6, 4.1.2
"""

import pytest

from .conftest import PUBLIC_PAGES

pytestmark = [pytest.mark.accessibility]

PAGE_IDS = [p[0] for p in PUBLIC_PAGES]


@pytest.mark.parametrize("page_id,path", PUBLIC_PAGES, ids=PAGE_IDS)
def test_header_and_nav_links_are_not_headings(driver, goto, page_id, path):
    """Header/menu links were rendered as h1, giving every page five titles."""
    goto(path)
    bad = driver.execute_script("""
        return [...document.querySelectorAll('header h1, nav h1, header h2, nav h2')]
            .map(h => (h.innerText || '').trim().slice(0, 40));
    """)
    assert not bad, f"{page_id}: headings inside header/nav: {bad}"


@pytest.mark.parametrize("page_id,path", PUBLIC_PAGES, ids=PAGE_IDS)
def test_footer_social_links_are_named(driver, goto, page_id, path):
    """Footer icon-only links need an aria-label (GitHub, LinkedIn, ...)."""
    goto(path)
    unnamed = driver.execute_script("""
        return [...document.querySelectorAll('footer a')]
            .filter(a => !((a.innerText || '').trim() || a.getAttribute('aria-label')
                           || a.getAttribute('aria-labelledby') || a.getAttribute('title')))
            .map(a => a.href);
    """)
    assert not unnamed, f"{page_id}: footer links with no accessible name: {unnamed}"


@pytest.mark.parametrize("page_id,path", PUBLIC_PAGES, ids=PAGE_IDS)
def test_page_loader_bar_is_hidden_from_screen_readers(driver, goto, page_id, path):
    """holy-loader injects an invalid role="bar"; it must be aria-hidden."""
    goto(path)
    bad = driver.execute_script("""
        return [...document.querySelectorAll('[role="bar"]')]
            .filter(e => !e.closest('[aria-hidden="true"]')).length;
    """)
    assert bad == 0, f"{page_id}: {bad} role=bar element(s) exposed to assistive tech"


def test_datasets_listing_has_a_title(driver, goto):
    """The datasets page has no visible title; it needs a visually hidden h1."""
    goto("/datasets")
    h1 = driver.execute_script(
        "return [...document.querySelectorAll('h1')].map(h => (h.textContent||'').trim());"
    )
    assert len(h1) == 1 and h1[0], f"/datasets h1s: {h1}"
