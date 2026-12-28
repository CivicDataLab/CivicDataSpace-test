# tests/provider/functional/test_prv_func_312_viewer_publication_save_refused.py
#
# A viewer of an organisation can open its draft publication's Details step, but renaming
# it must be refused: the editor shows the refusal, does not claim "All changes saved", and
# the API still holds the old name. Account 5 is viewer of test_org_4, whose admin (account 4)
# makes the draft and deletes it at teardown (roles as in api_056).

import uuid

import pytest

from pages.provider.create_publication_page import CreatePublicationPage
from pages.provider.route_i_page import RouteIPage
from pages.provider.route_l_routes_page import RouteLPage
from tests.api.smoke.test_api_056_org_role_matrix import ROLES, accounts  # noqa: F401 (fixture)

pytestmark = pytest.mark.functional

READ = "query($id: UUID!){ getPublication(publicationId:$id){ title } }"


def test_prv_func_312_viewer_rename_is_refused_and_not_reported_saved(driver, base_url, accounts):
    slot, org, admin_slot = ROLES["viewer"]
    admin = accounts[admin_slot]
    title = f"zz-auto-view-{uuid.uuid4().hex[:8]}"
    pid = admin.create_draft("publication", title, org)
    try:
        RouteIPage(driver).sign_in_as(base_url, slot)
        url = f"{base_url.rstrip('/')}/dashboard/organization/{admin.org_slug(org)}/publications/edit/{pid}/details"
        route = RouteLPage(driver)
        route.open(url, "Basic Information")
        route.wait_for_value("resourceName", title)
        page = CreatePublicationPage(driver)
        page.type_resource_name(f"{title}-renamed")
        assert page.toast_containing("permission"), f"{url}: the viewer's rename shows no permission refusal"
        assert page.save_status() != "All changes saved", f"{url}: a refused rename is reported as saved"
        saved = admin.gql(READ, {"id": pid})["data"]["getPublication"]["title"]
        assert saved == title, f"account {slot} (viewer of {org}) renamed publication {pid} to {saved!r} through the editor"
    finally:
        admin.delete("publication", pid, org)
