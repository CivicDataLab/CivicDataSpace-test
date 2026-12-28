# tests/provider/functional/test_prv_func_270_image_chart_wizard.py
#
# An image chart made and published through the chart wizard, as the org's admin:
# Add Chart -> pick a dataset -> Upload Image -> Continue creates the chart image
# and opens its Review & Publish step -> name it -> Publish. 211b covers a built
# chart this way; 222 only opens an image chart's routes after the API made it.
# The API must then hold a published image chart with that name, the uploaded
# file and the chosen dataset. The image chart is deleted at teardown.

import os
import re
import uuid

import pytest

from pages.provider.chart_wizard_page import ChartWizardPage
from tests.provider.smoke.test_prv_024_org_chart_and_publication_wizards import _published_dataset_with_a_file

pytestmark = pytest.mark.functional

IMAGE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "assets", "logo.png"))
READ_IMAGE = "query($i: UUID!){ resourceChartImage(imageId:$i){ name status image { name } dataset { title } } }"


@pytest.mark.timeout(600)
def test_prv_func_270_image_chart_is_created_and_published_from_the_wizard(driver, open_listing, provider_api, writable_org):
    dataset = _published_dataset_with_a_file(provider_api, writable_org)
    if not dataset:
        pytest.skip(f"{writable_org} has no published dataset to attach a chart image to")
    name = f"zz-auto-image-{uuid.uuid4().hex[:8]}"
    open_listing("org", "Charts")
    wizard = ChartWizardPage(driver).start()
    wizard.pick_dataset(dataset)
    wizard.upload_chart_image(IMAGE)
    wizard.continue_to_review()
    match = re.search(r"/charts/image/([0-9a-f-]{36})/edit/publish", driver.current_url)
    assert match, f"Continue did not open the image chart's Review & Publish step: {driver.current_url}"
    image_id = match.group(1)
    try:
        wizard.name_chart(name)
        wizard.publish_image()
        saved = provider_api.gql(READ_IMAGE, {"i": image_id}, provider_api.org_slug(writable_org))["data"]["resourceChartImage"]
        assert (saved["name"], saved["status"], saved["dataset"]["title"]) == (name, "PUBLISHED", dataset), saved
        assert (saved["image"] or {}).get("name", "").endswith(".png"), f"the uploaded image was not stored: {saved}"
    finally:
        error = provider_api.delete("chart", image_id, writable_org, "TypeResourceChartImage")
        assert not error, error
