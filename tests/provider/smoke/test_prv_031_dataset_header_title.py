# tests/provider/smoke/test_prv_031_dataset_header_title.py
#
# DataSpaceFrontend#587: a dataset's title can be edited in the editor header
# (pencil), and leaving the field saves it to the dataset. Before, the dataset
# editor's header had no Edit title.
#
# The draft is made through the API; `cleanup` deletes it.

import uuid

import pytest

from pages.provider.editor_wizard_page import EditorWizardPage

pytestmark = [pytest.mark.smoke]

DATASET = "query($id: UUID!){ getDataset(datasetId: $id){ title } }"


def _open_draft(driver, open_listing, provider_api, cleanup, kind, section):
    stem = f"zz-auto-587-{uuid.uuid4().hex[:8]}"
    record_id = provider_api.create_draft(kind, stem, None)
    cleanup.track(kind, record_id, None)
    table = open_listing("individual", section)
    table.search(stem)
    table.wait_for_rows(lambda rows: [r["title"] for r in rows] == [stem], f"The draft {stem!r} is not listed")
    table.row_action(stem, "Edit")
    EditorWizardPage(driver).wait_for_editor()
    return stem, record_id


def test_prv_031b_dataset_title_edits_in_the_header(driver, open_listing, provider_api, cleanup):
    stem, dataset_id = _open_draft(driver, open_listing, provider_api, cleanup, "dataset", "Datasets")
    wizard = EditorWizardPage(driver)
    renamed = f"{stem} renamed"
    wizard.rename_in_header("datasetTitle", renamed)
    wizard.wait_until_synced()

    body = provider_api.gql(DATASET, {"id": str(dataset_id)})
    assert not body.get("errors"), f"getDataset {dataset_id} failed: {body['errors']}"
    assert body["data"]["getDataset"]["title"] == renamed, (
        f"dataset {dataset_id}: header rename to {renamed!r} saved {body['data']['getDataset']['title']!r}")
    wizard.wait_with_timeout(20).until(lambda d: wizard.header_title() == renamed,
                                       message=f"the header still reads {wizard.header_title()!r} after the rename")
