# tests/provider/functional/test_prv_func_324_editor_submits_everywhere.py
#
# Every publish step, opened by an organisation's editor: the only way forward is
# Submit for review, and pressing it leaves a pending review for an admin. Records
# are made through the API and removed by the admin.

import pytest

from pages.provider.review_page import ReviewPage
from pages.provider.route_i_page import RouteIPage
from tests.api import review
from tests.api.review import ADMIN, EDITOR, ORG, parents, team_fixture  # noqa: F401 (fixtures)

pytestmark = [pytest.mark.functional, review.needs_review_api, review.needs_review_ui]

STEPS = [("dataset", "dataset/{}/edit/publish"), ("prompt", "dataset/{}/edit/publish"),
         ("usecase", "usecases/edit/{}/publish"), ("collaborative", "collaboratives/edit/{}/publish"),
         ("event", "events/edit/{}/preview"), ("publication", "publications/edit/{}/publish"),
         ("publication", "publications/preview/{}"), ("aimodel", "aimodels/edit/{}/publish"),
         ("chart", "charts/{}/edit/publish"), ("chartimage", "charts/image/{}/edit/publish")]


def fill_for_the_page(admin, item):
    """What a publish step asks for beyond what the API does."""
    if item.kind == "aimodel":
        ok = review.ok
        sector = ok(admin.gql("{ sectors { name } }"), "sectors")[0]["name"]  # by name: ids are ignored
        ok(admin.gql("mutation($i: UpdateAIModelInput!){ updateAiModel(input:$i){ success errors { nonFieldErrors } } }",
                     {"i": {"id": int(item.id), "domain": "GENERAL", "supportedLanguages": ["en"], "sectors": [sector],
                            "metadata": {"usageLicense": "Apache 2.0"}}}, admin._owner(item.org)), "updateAiModel")
    elif item.kind == "chart":
        found = review.ok(admin.gql("query($d: UUID!){ getDataset(datasetId:$d){ resources { id schema { id fieldName } } } }",
                                    {"d": item.parent}), "getDataset")
        columns = {c["fieldName"]: c["id"] for c in found["resources"][0]["schema"]}
        review.ok(admin.gql("mutation($i: ResourceChartInput!){ editResourceChart(chartInput:$i){ __typename } }",
                            {"i": {"chartId": item.id, "resource": item.resource, "type": "BAR",
                                   "options": {"xAxisColumn": str(columns["a"]), "yAxisColumn": [{"fieldName": str(columns["b"])}]}}},
                            admin._owner(item.org)), "editResourceChart")


@pytest.mark.parametrize("kind,path", STEPS, ids=[path.replace("/{}", "").replace("/", "-") + f"-{kind}" for kind, path in STEPS])
def test_prv_func_324_editor_only_submits_for_review(driver, base_url, team, parents, kind, path):
    editor, admin = team["editor"], team["admin"]
    with review.record(editor, admin, kind, ORG, parents(admin, ORG, kind)) as item:
        fill_for_the_page(admin, item)
        RouteIPage(driver).sign_in_as(base_url, EDITOR)
        driver.get(f"{base_url}/dashboard/organization/{admin.org_slug(ORG)}/{path.format(item.id)}")
        page = ReviewPage(driver)
        page.wait_for_button("Submit for review")
        assert page.publish_buttons() == [], f"an editor is offered {page.publish_buttons()} on the {kind}'s publish step"
        page.press("Submit for review")
        assert page.toast_shown("Sent for review"), "no 'Sent for review' toast"
        assert review.access(admin, item)["review"]["state"] == "PENDING"
