# tests/api/smoke/test_api_079_file_type_path_removed.py
#
# DataSpaceBackend#332: `path` is removed from DjangoFileType/DjangoImageType.
# Every file field (organisation/collaborative/use case/catalog/dataspace
# logo, collaborative cover image, resource file, publication block file,
# chart image, profile picture) now has no server-disk path to ask for --
# only name/url (plus size, width, height for images).
#
# Gated with deployed_pr so this is safe to merge into CI before the prod
# deploy gate (which runs `readonly`) serves the fix: it skips on prod until
# prod's /health/ git_sha includes the merge commit.

import pytest

pytestmark = [pytest.mark.api, pytest.mark.readonly, pytest.mark.deployed_pr("DataSpaceBackend#332")]

INTROSPECT = """
{
  fileType: __type(name: "DjangoFileType") { fields { name } }
  imageType: __type(name: "DjangoImageType") { fields { name } }
}
"""


@pytest.fixture(scope="module")
def field_names(anon_graphql_client):
    data = anon_graphql_client.query(INTROSPECT)
    return {
        "file": {f["name"] for f in data["fileType"]["fields"]},
        "image": {f["name"] for f in data["imageType"]["fields"]},
    }


@pytest.mark.smoke
def test_file_type_has_no_path_field(field_names):
    assert "path" not in field_names["file"], f"DjangoFileType still exposes path: {field_names['file']}"


@pytest.mark.smoke
def test_image_type_has_no_path_field(field_names):
    assert "path" not in field_names["image"], f"DjangoImageType still exposes path: {field_names['image']}"


@pytest.mark.smoke
def test_file_type_keeps_name_url_and_size(field_names):
    assert {"name", "url", "size"} <= field_names["file"], field_names["file"]


@pytest.mark.smoke
def test_image_type_keeps_name_url_size_and_dimensions(field_names):
    assert {"name", "url", "size", "width", "height"} <= field_names["image"], field_names["image"]
