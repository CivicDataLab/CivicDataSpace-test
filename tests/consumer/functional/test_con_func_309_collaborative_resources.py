# tests/consumer/functional/test_con_func_309_collaborative_resources.py
#
# What an anonymous visitor sees of the records connected to a published
# collaborative: one "Explore" section per kind, each card opening that record's
# own page, and no section for a kind that has nothing connected. The records are
# made and published through the API and deleted at teardown (conftest.py).

import pytest

from pages.consumer.published_item_page import DETAIL_PATHS, PublishedItemPage
from tests.api.collaborative_links import needs_resources_ui

pytestmark = [pytest.mark.functional]

# kind -> (section id, heading)
SECTIONS = {"dataset": ("datasets", "Datasets"), "usecase": ("use-cases", "Use Cases"),
            "publication": ("publications", "Publications"), "event": ("events", "Events")}


@pytest.fixture
def page(driver):
    return PublishedItemPage(driver)


@needs_resources_ui
def test_con_func_309a_every_connected_kind_is_shown_and_opens_its_page(page, base_url, collaborative_with_every_kind):
    c = collaborative_with_every_kind
    page.open_detail(base_url, "collaborative", c["slug"], c["title"])
    sections = page.explore_sections()
    links = {kind: page.explore_links(section) for kind, (section, _) in SECTIONS.items()}
    for kind, (section, heading) in SECTIONS.items():
        assert sections.get(section) == f"{heading} · 1", f"no {heading} section with one card: {sections}"
        assert len(links[kind]) == 1 and f"/{DETAIL_PATHS[kind]}/" in links[kind][0], f"{heading} cards link to {links[kind]}"
    for kind, item in c["items"].items():
        page.visit(links[kind][0])
        assert page.shows(item["title"], timeout=30), f"the {kind} card opens {links[kind][0]}, which does not show {item['title']!r}"


def test_con_func_309b_a_kind_with_nothing_connected_is_not_shown(page, base_url, published_collaborative):
    """This collaborative holds one dataset and nothing else."""
    c = published_collaborative
    page.open_detail(base_url, "collaborative", c["slug"], c["title"])
    sections = page.explore_sections()
    shown = [section for section, _ in SECTIONS.values() if section in sections]
    assert shown == ["datasets"], f"a collaborative with one dataset shows {sections}"
