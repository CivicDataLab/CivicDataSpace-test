# tests/provider/functional/test_prv_func_314_collaborative_resources_card.py
#
# The Resources card on a collaborative's Content step: a published item of each kind
# is found by name, connected, still there after a reload, and removed; the chips
# narrow the results to one kind; a new item of each kind is made in its own editor in the drawer
# and connected; a published
# collaborative shows its items but cannot change them; the drawer works from the
# keyboard and fits a 390px phone; all four kinds made in the drawer reach the public page;
# an event whose connect failed is kept and can be connected by search; a double press on Add
# Event makes one event. Add Event is the event editor itself, in a frame.
# Making a use case (290) and a dataset (291) from the card have their own files.
# Records are made through the API unless the test is about making one; all are
# deleted at teardown.

import re
import uuid

import pytest
from selenium.common.exceptions import TimeoutException
from selenium.webdriver import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys

from locators.provider.create_collaborative_locators import CreateCollaborativeLocators as L
from pages.provider.create_collaborative_page import CreateCollaborativePage
from pages.provider.event_editor_page import EventEditorPage
from pages.provider.create_dataset_page import CreateDatasetPage
from pages.provider.create_publication_page import CreatePublicationPage
from pages.provider.create_usecase_page import CreateUsecasePage
from tests.api import collaborative_links as links
from tests.api import publications as pub
from tests.api import publish_ready
from tests.api.publications import PDF_BYTES

pytestmark = [pytest.mark.functional, links.needs_resources_ui]
# Add Event became the event editor itself, shown in the drawer.
needs_event_editor = pytest.mark.deployed_pr("DataSpaceFrontend#615", site="HOME_URL_DEV")
# The other three followed.
needs_editors = pytest.mark.deployed_pr("DataSpaceFrontend#617", site="HOME_URL_DEV")
CLOSE_EDITOR = (By.CSS_SELECTOR, "a[aria-label='Close editor']")

LUMA = "https://lu.ma/embed/event/evt-zzauto/simple"


def make_event(driver, page, name, publish=True):
    """Add Event: fill its editor in the drawer, publish it there, and close it."""
    page.open_new("Add Event")
    with page.in_editor():
        editor = EventEditorPage(driver)
        editor.fill(name, "zz-auto Hall", "2030-01-01", "2030-01-02", LUMA)
        editor.press_continue()  # click_continue reads the outer page's address
        editor.publish_button()
        if publish:
            editor.publish()
        page.js_click(CLOSE_EDITOR)
    page.wait_for_no_drawer(60)


HEADINGS = {"dataset": "Datasets", "usecase": "Use Cases", "publication": "Publications", "event": "Events"}


@pytest.fixture
def open_content(driver, base_url, logged_in_provider, provider_api, writable_org):
    """Open a collaborative's Content step in the account's own organization."""
    def _open(collaborative_id):
        slug = provider_api.org_slug(writable_org)
        driver.get(f"{base_url}/dashboard/organization/{slug}/collaboratives/edit/{collaborative_id}/content")
        page = CreateCollaborativePage(driver)
        assert page.has_resources_card(), f"collaborative {collaborative_id}: Content shows no Resources card"
        return page
    return _open


@pytest.fixture
def draft(provider_api, cleanup, writable_org):
    record_id = provider_api.create_draft("collaborative", f"zz-auto-res-{uuid.uuid4().hex[:8]}", writable_org)
    cleanup.track("collaborative", record_id, writable_org)
    return record_id


def draft_in_drawer(driver, page, kind, name, path_to_file):
    """Add Resource for a use case, publication or dataset: name it in its own editor, then close it."""
    page.open_editor({"usecase": "Create Use Case", "publication": "Add Publication", "dataset": "Create Dataset"}[kind])
    with page.in_editor({"usecase": "Create Use Case", "publication": "Add Publication", "dataset": "Add Dataset"}[kind]):
        page.wait.until(lambda d: d.find_elements(*CLOSE_EDITOR))
        if kind == "usecase":
            editor = CreateUsecasePage(driver)
            editor.enter_title(name)
            editor.wait_until_synced()
        elif kind == "dataset":
            editor = CreateDatasetPage(driver)
            editor.upload_datafiles(path_to_file)
            editor.rename_in_header("datasetTitle", name)
            editor.wait_until_synced()
        else:
            # A publication is made when its first step is saved, so it needs a file.
            editor = CreatePublicationPage(driver)
            editor.attach_file(path_to_file)
            editor.press_continue()
            page.wait_with_timeout(60).until(lambda d: "/publications/edit/" in page.frame_path(),
                                             message="the publication was never saved")
        page.js_click(CLOSE_EDITOR)
    page.wait_for_no_drawer(60)


def linked(api, collaborative_id, kind):
    field = links.LINKS[kind][0]
    return links.ids(links.read(api, collaborative_id, "%s { id }" % field)[field])


@pytest.mark.parametrize("kind", list(HEADINGS))
def test_prv_func_314a_find_connect_and_remove_an_item(open_content, draft, provider_api, writable_org, kind):
    word = f"zzauto{uuid.uuid4().hex[:8]}"
    name, heading = f"{word} {kind} to connect", HEADINGS[kind]
    with links.published(provider_api, kind, writable_org, name) as item:
        provider_api.wait_until_searchable(kind, name)
        page = open_content(draft)
        assert "No resources connected yet." in page.get_page_text(), "an empty card does not say nothing is connected"
        page.connect_item(heading, name, search=word)
        assert linked(provider_api, draft, kind) == [str(item)], f"the API does not hold {kind} {item} after connecting it"
        page.reload()
        assert page.is_connected(heading, name), f"{name!r} is not under {heading} after a reload"
        others = [h for h in HEADINGS.values() if h != heading and page.has_group(h)]
        assert not others, f"groups with nothing connected are shown: {others}"

        page.remove_connected(name)
        page.wait_with_timeout(20).until(lambda d: linked(provider_api, draft, kind) == [],
                                         message=f"the API still links {kind} {item} after it was removed")


def test_prv_func_314b_chips_narrow_the_results_to_one_kind(open_content, draft, provider_api, writable_org):
    word = f"zzauto{uuid.uuid4().hex[:8]}"
    names = {kind: f"{word} chip {kind}" for kind in ("publication", "event")}
    with links.published(provider_api, "publication", writable_org, names["publication"]), \
            links.published(provider_api, "event", writable_org, names["event"]):
        for kind, name in names.items():
            provider_api.wait_until_searchable(kind, name)
        page = open_content(draft)
        page.search_picker(L.RESOURCE_SEARCH, word)
        both = sorted(names.values())
        assert page.wait_for_results(word, both) == both, "All does not list both kinds"
        # A button without a border class shows the browser's own "outset" border (DataSpaceFrontend#606).
        framed = page.driver.execute_script(
            "return [...document.querySelectorAll('main button')].filter(b => b.offsetParent && getComputedStyle(b).borderTopStyle === 'outset'"
            " && parseFloat(getComputedStyle(b).borderTopWidth) > 0).map(b => b.innerText.trim().slice(0, 40))")
        assert not framed, f"buttons with the browser's default border: {framed}"
        for chip, want in (("Publications", [names["publication"]]), ("Events", [names["event"]]), ("Datasets", []), ("All", both)):
            page.press_chip(chip)
            assert page.wait_for_results(word, want) == want, f"{chip} lists {page.search_results(word)}, expected {want}"


@pytest.fixture
def new_name(provider_api, writable_org):
    """A unique name. What a drawer made under it is unpublished and deleted, even if it was never connected."""
    name = f"zzauto{uuid.uuid4().hex[:8]} from the drawer"
    yield name
    for kind in ("publication", "event"):
        for row in provider_api.listing(kind, writable_org)["data"]:
            if name in (row.get("title"), row.get("name")):
                links.remove(provider_api, kind, row["id"], writable_org)


def connected_record(api, collaborative_id, kind, org, fields, status="PUBLISHED"):
    """The one record of `kind` the collaborative holds, in `status` and owned by `org`."""
    field = links.LINKS[kind][0]
    found = links.read(api, collaborative_id, "%s { id status organization { id } %s }" % (field, fields))[field]
    assert len(found) == 1, f"collaborative {collaborative_id} holds {found} after making one {kind}"
    [record] = found
    assert record["status"] == status, f"{kind} {record['id']} was connected as {record['status']}, not {status}: {record}"
    assert str((record["organization"] or {}).get("id")) == str(links.orgs(api)[org]), f"{kind} does not belong to {org}: {record}"
    return record


@needs_editors
@pytest.mark.parametrize("kind", ["usecase", "publication", "dataset"])
def test_prv_func_314d_each_other_kind_is_made_in_its_editor_and_connected(
        driver, open_content, draft, provider_api, writable_org, sample_csv_path, tmp_path, kind):
    """A use case, publication or dataset made in the drawer is connected as a draft of the organization."""
    name = f"zzauto{uuid.uuid4().hex[:8]} {kind} from the drawer"
    pdf = tmp_path / "zz-auto-made.pdf"
    pdf.write_bytes(PDF_BYTES)
    page = open_content(draft)
    try:
        draft_in_drawer(driver, page, kind, name, str(pdf) if kind == "publication" else sample_csv_path)
        page.wait_with_timeout(30).until(lambda d: linked(provider_api, draft, kind),
                                         message=f"the {kind} was never connected")
        fields = {"usecase": "title", "publication": "title blocks { id }", "dataset": "title resources { id }"}[kind]
        record = connected_record(provider_api, draft, kind, writable_org, fields, status="DRAFT")
        if kind == "publication":
            assert len(record["blocks"]) == 1, record
        else:
            assert record["title"] == name, record
        if kind == "dataset":
            assert len(record["resources"]) == 1, f"the file uploaded in the drawer is not on the dataset: {record}"
    finally:
        for record_id in linked(provider_api, draft, kind):
            links.remove(provider_api, kind, record_id, writable_org)


@needs_event_editor
def test_prv_func_314e_new_event_is_published_and_connected(
        driver, open_content, draft, new_name, provider_api, writable_org):
    page = open_content(draft)
    make_event(driver, page, new_name)
    assert page.is_connected("Events", new_name), f"{new_name!r} is not listed under Events after it was made"
    record = connected_record(provider_api, draft, "event", writable_org, "name location startDate endDate")
    got = [record["name"], record["location"], record["startDate"][:10], record["endDate"][:10]]
    assert got == [new_name, "zz-auto Hall", "2030-01-01", "2030-01-02"]


def test_prv_func_314f_published_collaborative_is_read_only(open_content, provider_api, writable_org):
    name = f"zzauto{uuid.uuid4().hex[:8]} event to keep"
    with links.published(provider_api, "event", writable_org, name) as event:
        cid = links.ready(provider_api, "collaborative", writable_org)
        try:
            links.connect(provider_api, cid, "event", event)
            links.set_published(provider_api, "collaborative", cid)
            page = open_content(cid)
            assert page.is_connected("Events", name, timeout=30), f"published collaborative {cid} does not show its event"
            assert page.edit_controls() == [], f"published collaborative {cid} still offers {page.edit_controls()}"
            assert re.search("unpublish", page.get_page_text(), re.I), "nothing says to unpublish it first"
        finally:
            links.remove(provider_api, "collaborative", cid, writable_org)


@needs_event_editor
def test_prv_func_314g_drawer_works_from_the_keyboard(open_content, draft):
    page = open_content(draft)
    page.tab_to("Add Resource").press_enter()
    page.wait_for_drawer("Add Resource")
    page.press_escape().wait_for_no_drawer()
    assert page.focused_text() == "Add Resource", f"Escape left the focus on {page.focused_text()!r}"

    page.press_enter().wait_for_drawer("Add Resource")
    page.tab_to("Add Event").press_enter()
    # Inside the editor it is the editor's own X, reached and pressed by keyboard.
    with page.in_editor():
        page.wait.until(lambda d: d.find_elements(*CLOSE_EDITOR))[0].send_keys(Keys.ENTER)
    page.wait_for_no_drawer(30)
    assert page.focused_text() == "Add Resource", f"closing the editor left the focus on {page.focused_text()!r}"


@needs_editors
def test_prv_func_314h_card_and_drawers_fit_a_phone(open_content, draft, provider_api, writable_org):
    name = f"zzauto{uuid.uuid4().hex[:8]} event with a long name that has to wrap or be cut on a narrow phone screen"
    with links.published(provider_api, "event", writable_org, name) as event:
        links.connect(provider_api, draft, "event", event)
        page = open_content(draft).use_phone_width(390)
        assert page.is_connected("Events", name, timeout=30)
        problems = {"card": page.sideways_overflow()}
        page.open_resource_chooser()
        problems["choices"] = page.sideways_overflow()
        page.press_escape().wait_for_no_drawer()
        for choice, title in page.DRAWERS.items():
            page.open_editor(choice)
            with page.in_editor(title):
                page.wait.until(lambda d: d.find_elements(*CLOSE_EDITOR))
                extra = page.driver.execute_script("return document.documentElement.scrollWidth - innerWidth")
                problems[choice] = [f"the editor is {extra}px too wide"] if extra > 1 else []
                page.js_click(CLOSE_EDITOR)
            page.wait_for_no_drawer(30)
        for kind in HEADINGS:
            for record_id in linked(provider_api, draft, kind):
                if record_id != str(event):
                    links.remove(provider_api, kind, record_id, writable_org)
    problems = {where: found for where, found in problems.items() if found}
    assert not problems, f"wider than a 390px screen: {problems}"


@needs_editors
@pytest.mark.timeout(600)
def test_prv_func_314i_all_four_kinds_from_the_drawer_to_the_public_page(
        driver, base_url, open_content, provider_api, writable_org, sample_csv_path, tmp_path):
    """The whole journey: make one of each kind on one collaborative, publish it on screen, and read its public page."""
    word = f"zzauto{uuid.uuid4().hex[:8]}"
    names = {heading: f"{word} new {kind}" for kind, heading in HEADINGS.items()}
    pdf = tmp_path / "zz-auto-journey.pdf"
    pdf.write_bytes(PDF_BYTES)
    collaborative = f"{word} journey"
    cid = links.ready(provider_api, "collaborative", writable_org, collaborative)
    try:
        page = open_content(cid)
        held = linked(provider_api, cid, "dataset")
        make_event(driver, page, names["Events"])
        for kind, heading in (("dataset", "Datasets"), ("publication", "Publications"), ("usecase", "Use Cases")):
            draft_in_drawer(driver, page, kind, names[heading], str(pdf) if kind == "publication" else sample_csv_path)
        # Made as drafts in the drawer; filled in and published through the API, as their own editors' tests cover that.
        made = {kind: [i for i in linked(provider_api, cid, kind) if i not in (held if kind == "dataset" else [])]
                for kind in ("dataset", "publication", "usecase")}
        client = provider_api.client
        publish_ready.make_dataset_publishable(client, made["dataset"][0], tags=("zz-auto",))
        publish_ready.make_use_case_publishable(client, made["usecase"][0])
        done = pub.update(client, made["publication"][0], **{**pub.complete_fields(client), "title": names["Publications"]})
        assert done["success"], done
        for kind, ids in made.items():
            links.set_published(provider_api, kind, ids[0])
        page = open_content(cid)
        missing = [h for h, name in names.items() if not page.is_connected(h, name)]
        assert not missing, f"made in the drawer but not listed on the card: {missing}"

        page.click_continue("publish")
        page.click_publish(collaborative)
        assert page.is_published(), f"collaborative {cid} is not listed as Published"

        page = open_content(cid)
        assert not [h for h, name in names.items() if not page.is_connected(h, name)], "the published card lost an item"
        assert page.edit_controls() == [], f"published collaborative {cid} still offers {page.edit_controls()}"

        slug = links.read(provider_api, cid, "slug")["slug"]
        driver.get(f"{base_url}/collaboratives/{slug}")
        try:
            page.wait_with_timeout(40).until(lambda d: all(name in page.get_page_text() for name in names.values()))
        except TimeoutException:
            text = page.get_page_text()
            pytest.fail(f"/collaboratives/{slug} does not show {[n for n in names.values() if n not in text]}")
    finally:
        fields = " ".join("%s { id %s }" % (links.LINKS[k][0], "name" if k == "event" else "title") for k in HEADINGS)
        held = links.read(provider_api, cid, fields)
        links.remove(provider_api, "collaborative", cid, writable_org)
        for kind in ("usecase", "event", "publication", "dataset"):
            for row in held[links.LINKS[kind][0]]:
                if word in (row.get("title") or row.get("name")):  # never the dataset it was made publishable with
                    links.remove(provider_api, kind, row["id"], writable_org)


# Loses the connection of the first request that holds window.zzFailWord; it never reaches the backend.
# Installed before the page loads, because the app keeps its own reference to fetch.
FAIL_ONCE = """(() => {
  const real = window.fetch; window.zzFailed = 0;
  window.fetch = function (input, init) {
    if (window.zzFailWord && !window.zzFailed && String(init && init.body).includes(window.zzFailWord)) {
      window.zzFailed++;
      return Promise.reject(new TypeError('Failed to fetch'));
    }
    return real.apply(this, arguments);
  };
})();"""


@needs_event_editor
def test_prv_func_314j_a_failed_connect_keeps_the_event_to_connect_by_search(
        driver, open_content, draft, new_name, provider_api, writable_org):
    """The event is made and published, then connecting it fails: it is kept, and connects from the search box."""
    driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {"source": FAIL_ONCE})
    page = open_content(draft)
    driver.execute_script("window.zzFailWord = 'addEventToCollaborative'")
    make_event(driver, page, new_name)
    page.wait_with_timeout(40).until(lambda d: d.execute_script("return window.zzFailed"),
                                     message="the connect request was never made")
    page.wait_with_timeout(20).until(lambda d: "saved but not connected" in d.find_element(By.TAG_NAME, "body").text,  # a toast
                                     message="nothing says the event was not connected")
    assert linked(provider_api, draft, "event") == [], "the event was connected although the request failed"

    provider_api.wait_until_searchable("event", new_name)
    page.connect_item("Events", new_name, search=new_name.split()[0])
    connected_record(provider_api, draft, "event", writable_org, "name")
    made = [r for r in provider_api.listing("event", writable_org)["data"] if r.get("name") == new_name]
    assert len(made) == 1, f"there is more than one event: {made}"


@needs_event_editor
def test_prv_func_314k_two_presses_on_add_event_make_one_event(
        open_content, draft, provider_api, writable_org):
    """A double press on the choice opens one editor and connects one event."""
    page = open_content(draft).open_resource_chooser()
    choice = page.driver.find_element(By.XPATH, L.CHOICE.format(name="Add Event"))
    page.driver.execute_script("arguments[0].click(); arguments[0].click();", choice)  # the drawer may still be sliding in
    with page.in_editor():
        page.wait.until(lambda d: d.find_elements(*CLOSE_EDITOR))
        page.js_click(CLOSE_EDITOR)
    page.wait_for_no_drawer(60)
    try:
        page.wait_with_timeout(30).until(lambda d: linked(provider_api, draft, "event"))
        made = linked(provider_api, draft, "event")
        assert len(made) == 1, f"two presses connected {made}"
    finally:
        for event in linked(provider_api, draft, "event"):
            links.remove(provider_api, "event", event, writable_org)
