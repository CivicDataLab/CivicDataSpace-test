# tests/consumer/smoke/test_con_cov_c1_publisher_logo_fit.py
#
# DataSpaceFrontend#598: on the dataset cover, an organization's logo now fits
# inside its circle (object-fit: contain) instead of being cropped to fill it;
# a person's photo still fills it (cover). The person case is the control.
# Datasets are picked from the public API; a shape nobody has is a skip.

import os

import pytest

from pages.consumer.dataset_detail_page import DatasetDetailPage
from utils.dataset_api import HEAVY_TIMEOUT
from utils.usecase_api import gql

pytestmark = [pytest.mark.smoke, pytest.mark.pending_pr("DataSpaceFrontend#598")]

BASE_URL = os.getenv("HOME_URL_DEV", "https://dev.civicdataspace.in")
QUERY = """{ datasets(includePublic: true, pagination: {limit: 500}) {
  id status isIndividualDataset user { profilePicture { url } } organization { logo { url } } } }"""


@pytest.fixture(scope="module")
def with_image():
    """{'organization': id, 'person': id}: a published dataset whose publisher has an image, per kind."""
    api = os.getenv("API_BASE_URL")
    if not api:
        pytest.skip("API_BASE_URL not set: cannot pick datasets")
    picked = {}
    for d in gql(api, QUERY, timeout=HEAVY_TIMEOUT)["datasets"]:
        kind = "person" if d["isIndividualDataset"] else "organization"
        image = (d["user"] or {}).get("profilePicture") if kind == "person" else (d["organization"] or {}).get("logo")
        if d["status"] == "PUBLISHED" and (image or {}).get("url"):
            picked.setdefault(kind, d["id"])
    return picked


@pytest.mark.parametrize("kind,fit", [("organization", "contain"), ("person", "cover")])
def test_con_cov_c1_publisher_image_fit(kind, fit, with_image, driver):
    if kind not in with_image:
        pytest.skip(f"no published dataset whose {kind} publisher has an image")
    got = DatasetDetailPage(driver).open(BASE_URL, with_image[kind]).publisher_image_fit()
    assert got == fit, f"dataset {with_image[kind]}: {kind} publisher image is object-fit {got!r}, expected {fit!r} (#598)"
