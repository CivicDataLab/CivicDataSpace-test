# tests/provider/functional/test_prv_func_225_event_routes.py
#
# Every signed-in event route, opened by URL as the individual and as the
# organisation's admin: the listing, the edit redirect, Details and Review & Publish
# must show the draft the API holds. An account with no role in the organisation is
# refused its edit page. Drafts are deleted at teardown.

import os
import re
import time
import uuid

import pytest

from pages.home_page import HomePage
from pages.provider.event_editor_page import EventEditorPage
from pages.provider.listing_table_page import ListingTablePage
from pages.provider.route_l_routes_page import RouteLPage

pytestmark = pytest.mark.functional

SCOPES = ["individual", "org"]
LOCATION = "Zz Auto Hall, Route City"
EMBED = "https://lu.ma/embed/event/evt-zzauto/simple"
UPDATE = "mutation($i: UpdateEventInput!){ updateEvent(input:$i){ success } }"


def _draft(driver, open_listing, provider_api, cleanup, writable_org, scope, full=False):
    """(page, dashboard base URL, event id, name) for a draft owned by `scope`."""
    name = f"zz-auto-rt-{uuid.uuid4().hex[:8]}"
    org = writable_org if scope == "org" else None
    eid = provider_api.create_draft("event", name, org_name=org)
    cleanup.track("event", eid, org)
    fields = {"id": eid, "location": LOCATION, "startDate": "2030-01-01", "endDate": "2030-01-02", "lumaEmbed": EMBED} if full else None
    if fields:
        body = provider_api.gql(UPDATE, {"i": fields}, org)
        assert not body.get("errors") and body["data"]["updateEvent"]["success"], f"Could not fill the event {eid}: {body}"
    open_listing(scope, "Events")
    base = re.sub(r"/events.*", "", driver.current_url)
    assert re.search(r"/dashboard/(self|organization)/[^/]+$", base), f"Unexpected dashboard URL {driver.current_url}"
    return RouteLPage(driver), base, eid, name


@pytest.mark.parametrize("scope", SCOPES)
def test_prv_func_225a_listing_and_edit_redirect_open_the_draft(driver, open_listing, provider_api, cleanup, writable_org, scope):
    page, base, eid, name = _draft(driver, open_listing, provider_api, cleanup, writable_org, scope)
    text = page.open(f"{base}/events", "Create Event", name)
    assert "Draft" in text, f"{base}/events: the draft {name!r} is not marked Draft"
    ListingTablePage(driver).row_action(name, "Edit")
    page.wait_with_timeout(30).until(lambda d: f"/events/edit/{eid}" in d.current_url, f"Edit on {name!r} did not open /events/edit/{eid}")
    edit = f"{base}/events/edit/{eid}"
    page.open(edit, "Luma embed", "Public visibility")
    page.wait_with_timeout(30).until(lambda d: d.current_url.split("?")[0] == f"{edit}/details",
                                     f"{edit} did not redirect to Details: {driver.current_url}")


@pytest.mark.parametrize("scope", SCOPES)
def test_prv_func_225b_details_holds_the_saved_event(driver, open_listing, provider_api, cleanup, writable_org, scope):
    page, base, eid, name = _draft(driver, open_listing, provider_api, cleanup, writable_org, scope, full=True)
    url = f"{base}/events/edit/{eid}/details"
    page.open(url, "Luma embed", "Public visibility")
    for field, want, tag in (("eventName", name, "input"), ("eventLocation", LOCATION, "input"),
                             ("eventStartDate", "2030-01-01", "input"), ("eventEndDate", "2030-01-02", "input")):
        try:
            page.wait_for_value(field, want, tag)
        except Exception:
            raise AssertionError(f"{url}: field {field} holds {page.value_of(field, tag)!r}, the API holds {want!r}") from None
    # The editor shows a saved embed URL wrapped as an iframe.
    page.wait_with_timeout(30).until(lambda d: EMBED in page.value_of("lumaEmbed", "textarea"),
                                     f"{url}: the embed field does not hold {EMBED!r}: {page.value_of('lumaEmbed', 'textarea')!r}")


@pytest.mark.parametrize("scope", SCOPES)
def test_prv_func_225c_preview_shows_the_saved_event(driver, open_listing, provider_api, cleanup, writable_org, scope):
    page, base, eid, name = _draft(driver, open_listing, provider_api, cleanup, writable_org, scope, full=True)
    url = f"{base}/events/edit/{eid}/preview"
    text = page.open(url, "Review & Publish", "Check your information before making this content available publicly.", name, LOCATION)
    editor = EventEditorPage(driver)
    assert editor.preview_value("NAME") == name, f"{url}: NAME is {editor.preview_value('NAME')!r}, expected {name!r}"
    assert editor.preview_value("LOCATION") == LOCATION, f"{url}: LOCATION is {editor.preview_value('LOCATION')!r}"
    assert "Needs attention" not in text, f"{url}: a complete event is reported as not ready: {text[-500:]!r}"
    assert "evt-zzauto" in editor.preview_iframe_src(), f"{url}: the preview iframe does not point at the saved embed"


def test_prv_func_225d_incomplete_event_preview_says_what_is_missing(driver, open_listing, provider_api, cleanup, writable_org):
    page, base, eid, name = _draft(driver, open_listing, provider_api, cleanup, writable_org, "individual")
    url = f"{base}/events/edit/{eid}/preview"
    text = page.open(url, "Review & Publish", name)
    assert EventEditorPage(driver).preview_value("LOCATION") == "—", f"{url}: an empty location is not shown as a dash"
    assert "Needs attention" in text, f"{url}: an event with no location, dates or embed is not flagged: {text[-500:]!r}"


def test_prv_func_225e_account_without_a_role_is_refused_the_edit_page(driver, base_url, provider_api, cleanup, writable_org, outsider):
    """The outsider has no role in the organisation: its draft's name and location must not be shown."""
    name = f"zz-auto-rt-{uuid.uuid4().hex[:8]}"
    eid = provider_api.create_draft("event", name, org_name=writable_org)
    cleanup.track("event", eid, writable_org)
    provider_api.gql(UPDATE, {"i": {"id": eid, "location": LOCATION}}, writable_org)
    slug = provider_api.org_slug(writable_org)
    email, password = os.getenv(f"TEST_EMAIL_{outsider}"), os.getenv(f"TEST_PASSWORD_{outsider}")
    if not (email and password):
        pytest.skip(f"TEST_EMAIL_{outsider} / TEST_PASSWORD_{outsider} not set")
    home = HomePage(driver, base_url)
    home.load()
    home.go_to_login(flow="provider", email=email, password=password, reuse_session=False)
    page = RouteLPage(driver)
    url = f"{base_url.rstrip('/')}/dashboard/organization/{slug}/events/edit/{eid}/details"
    driver.get(url)
    page.wait_with_timeout(30).until(lambda d: d.execute_script("return document.readyState") == "complete")
    time.sleep(8)  # the page asks for the draft after load; give a refusal time to show
    text = driver.find_element("tag name", "body").text
    values = page.values_of_inputs()
    assert name not in text and name not in values, f"{url}: a user with no role in {writable_org} was shown the event's name"
    assert LOCATION not in text and LOCATION not in values, f"{url}: a user with no role was shown the event's location"
