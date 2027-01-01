# tests/provider/functional/test_prv_func_323_drawer_as_editor.py
#
# The four forms behind Add Resource on a collaborative, used by an organisation's
# editor (DataSpaceFrontend#619): each button reads Submit for review, and what it
# makes is connected as a draft with a pending review. Made in test_org_5 and
# removed by the admin.

import uuid

import pytest
from selenium.webdriver.common.by import By

from locators.provider.create_collaborative_locators import CreateCollaborativeLocators as L
from pages.provider.create_collaborative_page import CreateCollaborativePage
from pages.provider.event_editor_page import EventEditorPage
from pages.provider.route_i_page import RouteIPage
from tests.api import collaborative_links as links
from tests.api import review
from tests.api.publications import PDF_BYTES
from tests.api.review import ADMIN, EDITOR, ORG, team_fixture  # noqa: F401 (fixture)
from tests.data.test_data import CollaborativeTestData

pytestmark = [pytest.mark.functional, review.needs_review_api,
              pytest.mark.deployed_pr("DataSpaceFrontend#619", site="HOME_URL_DEV")]


@pytest.mark.parametrize("kind", ["dataset", "usecase", "publication", "event"])
def test_prv_func_323_editor_submits_from_the_drawer(driver, base_url, team, sector_name, sample_csv_path,
                                                     sample_logo_path, tmp_path, kind):
    editor, admin = team["editor"], team["admin"]
    slug = admin.org_slug(ORG)
    name = f"zzauto{uuid.uuid4().hex[:8]} {kind} from the drawer"
    field = links.LINKS[kind][0]
    with review.record(editor, admin, "collaborative", ORG, complete=False) as collaborative:
        parent = None
        if kind == "usecase":
            dataset_id, _ = review.published_parent(admin, ORG)
            parent = review.Record("dataset", dataset_id, ORG)
        try:
            RouteIPage(driver).sign_in_as(base_url, EDITOR)
            driver.get(f"{base_url}/dashboard/organization/{slug}/collaboratives/edit/{collaborative.id}/content")
            page = CreateCollaborativePage(driver)
            page.wait_for_editor()
            page.choose_resource({"dataset": "Create Dataset", "usecase": "Create Use Case",
                                  "publication": "Add Publication", "event": "Add Event"}[kind])
            if kind == "dataset":
                page.fill_new_dataset(name, "zz-auto editor dataset", sector_name, "CC BY 4.0 (Attribution)",
                                      sample_csv_path)
            elif kind == "usecase":
                page.fill_new_usecase(name, "zz-auto editor use case", sector_name, CollaborativeTestData.SDG_GOALS,
                                      review.state(admin, parent)[1], sample_logo_path)
            elif kind == "publication":
                pdf = tmp_path / "zz-auto-editor.pdf"
                pdf.write_bytes(PDF_BYTES)
                page.fill_new_publication(name, "zz-auto editor publication", sector_name, "India", str(pdf))
            else:
                EventEditorPage(driver).fill(name, "zz-auto Hall", "2030-01-01", "2030-01-02",
                                             "https://lu.ma/embed/event/evt-zzauto/simple")
            publish_labels = driver.find_elements(By.XPATH, L.DRAWER[1] + "//button[contains(., 'Create & Add') or contains(., 'Publish')]")
            assert not publish_labels, f"the editor's {kind} form offers {[b.text for b in publish_labels]}"
            page.submit_drawer("Submit for review").wait_for_no_drawer(90)

            [made] = links.read(admin, collaborative.id, "%s { id status }" % field)[field]
            assert made["status"] == "DRAFT", made
            assert review.access(admin, review.Record(kind, made["id"], ORG))["review"]["state"] == "PENDING"
        finally:
            for item in links.read(admin, collaborative.id, "%s { id }" % field)[field]:
                made_record = review.Record(kind, item["id"], ORG)
                review.withdraw(admin, made_record)
                review.remove(admin, made_record)
            if parent:
                review.remove(admin, parent)
