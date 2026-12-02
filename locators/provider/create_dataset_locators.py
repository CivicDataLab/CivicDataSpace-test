# locators/provider/create_dataset_locators.py
#
# Dataset-only parts of the wizard (/dataset/<id>/edit/{resources,metadata,publish}).
# Shared wizard parts: EditorWizardLocators.

from locators.provider.editor_wizard_locators import EditorWizardLocators as W


class CreateDatasetLocators:
    # ---- Dataset type modal (from "Create Dataset" on the list) ----
    # Old modal (h3 cards, "Create Dataset") and the DatasetTypeModal from
    # DataSpaceFrontend d9eb41a1 (radio cards, "Add New Dataset", "Continue").
    MODAL_TITLE = (
        "//h2[contains(., 'Create New Dataset')] | //div[contains(., 'Select the type of dataset')]"
        " | //div[@role='dialog'][.//*[contains(text(), 'Add New Dataset')]]"
    )
    DATA_DATASET_CARD = (
        "//button[.//h3[normalize-space()='Data Dataset']]"
        " | //div[@role='dialog']//button[@role='radio'][.//*[normalize-space()='Dataset']]"
    )
    PROMPT_DATASET_CARD = (
        "//button[.//h3[normalize-space()='Prompt Dataset']]"
        " | //div[@role='dialog']//button[@role='radio'][.//*[normalize-space()='Prompt Dataset']]"
    )
    # Scoped to the modal: the header has its own "Create Dataset" button.
    CREATE_DATASET_BUTTON = (
        "//div[@role='dialog']//button[normalize-space()='Create Dataset' or normalize-space()='Continue']"
    )

    # ---- Steps: buttons in the Progress nav, labelled then subtitled ----
    STEP_BUTTON = "//main//button[starts-with(normalize-space(),'{label}')]"
    # Creating a dataset lands on Data Files, where this step button is the first sign of the editor.
    TAB_METADATA = STEP_BUTTON.format(label="Metadata")

    # ---- Metadata ----
    TITLE_INPUT = "//input[@name='title']"
    DESCRIPTION = "//main//div[contains(@class, 'ql-editor') and @contenteditable='true']"
    DATE_CREATED_INPUT = W.FIELD_INPUT.format(label="Date of Creation of Dataset")
    SOURCE_INPUT = "//input[@id=//label[normalize-space()='Source Website']/@for]"
    LICENSE_SELECT = W.SELECT_BY_LABEL.format(label="License")
    DESCRIPTION_COUNTER = "//main//*[starts-with(normalize-space(),'Character limit:')]"
    # Access type cards: value PUBLIC / RESTRICTED.
    ACCESS_TYPE_RADIOS = "//main//button[@role='radio']"

    # Read by tests/test_pill_locators.py to keep chip getters field-scoped.
    SECTOR_CHIPS = W.FIELD_CHIPS.format(label="Sector")
    TAG_CHIPS = W.FIELD_CHIPS.format(label="Tags")
    GEOGRAPHY_CHIPS = W.FIELD_CHIPS.format(label="Geography")

    # ---- Data Files / Prompt Files ----
    DATAFILES_INPUT = "//main//input[@type='file']"
    # One <article> per uploaded file, labelled by its name.
    UPLOADED_FILE_NAMES = "//main//article//p[@id=ancestor::article[1]/@aria-labelledby]"
    UPLOADED_FILE_NAME = UPLOADED_FILE_NAMES + "[normalize-space()='{name}']"
    VIEW_FILE_BUTTON = "//main//article[.//p[normalize-space()='{name}']]//button[normalize-space()='View']"
    DELETE_FILE_BUTTON = "//main//article[.//p[normalize-space()='{name}']]//button[normalize-space()='Delete']"
    CONFIRM_DELETE_FILE = "//*[@role='alertdialog']//button[normalize-space()='Delete File']"
    PROMPT_FILE_SHEET = "//*[@role='dialog'][.//h2[normalize-space()='Prompt File Details']]"
    SHEET_CLOSE_BUTTON = PROMPT_FILE_SHEET + "//button[normalize-space()='Close']"
    PROMPT_FORMAT_SELECT = PROMPT_FILE_SHEET + W.SELECT_BY_LABEL.format(label="Prompt Format")

    # ---- Data Files > Public Platform (DataSpace#251) ----
    PUBLIC_PLATFORM_TAB = "//main//button[normalize-space()='Public Platform']"
    PLATFORM_SELECT = "//main//button[@role='combobox'][normalize-space()='Select a platform...']"
    PLATFORM_URL_INPUT = "//main//input[@name='datasetUrl']"
    GENERATE_BUTTON = "//main//button[normalize-space()='Generate']"
    FILE_UPLOAD_TAB = "//main//button[normalize-space()='File Upload']"
    # The "Change upload method?" confirm shown when the other method is already in use.
    SWITCH_DIALOG = "//*[@role='alertdialog'][.//h2[normalize-space()='Change upload method?']]"
    SWITCH_DIALOG_BUTTON = SWITCH_DIALOG + "//button[normalize-space()='{label}']"
    TOAST = "//*[normalize-space(text())='{text}']"  # toasts render outside <main>
    FILE_ROW_TEXT = "//main//*[text()[contains(normalize-space(.), '{text}')]]"

    # ---- Review & Publish ----
    PUBLISH_DATASET_BUTTON = "//main//button[normalize-space()='Publish Dataset']"

    # A data file's details sheet ("View"): one description box per column, named by the schema row id.
    FILE_SHEET = "//*[@role='dialog']"
    COLUMN_DESCRIPTION = FILE_SHEET + "//textarea[@name='field-{field_id}']"
