# locators/provider/editor_wizard_locators.py
#
# The step-by-step editor shared by use cases, collaboratives and other
# entities since DataSpaceFrontend#470/#504: a Progress nav, autosaving fields,
# and Continue / Publish <Entity> buttons.

from selenium.webdriver.common.by import By


class EditorWizardLocators:
    # The header's inline title (provider-flow WizardHeader): pencil, then a field named per entity.
    EDIT_TITLE = (By.XPATH, "//button[@aria-label='Edit title']")
    HEADER_TITLE_INPUT = "//input[@name='{name}']"
    HEADER_TITLE = (By.XPATH, "//*[@title and following-sibling::button[@aria-label='Edit title']]")
    # Field labels carry `for=` (the required * is CSS, not text).
    FIELD_INPUT = "//input[@id=//label[normalize-space()='{label}']/@for]"
    FIELD_CHIPS = FIELD_INPUT + "/preceding-sibling::span//span[@title]"

    # A button-style select (Radix) names its options' container in aria-controls.
    SELECT_BY_LABEL = "//button[@id=//label[normalize-space()='{label}']/@for]"
    SELECT_OPTION = "//*[@id='{listbox}']//*[@role='option' and normalize-space()='{text}']"
    LISTBOX_OPTIONS = "//*[@id='{listbox}']//*[@role='option']"

    # Geography options read "<name> (<parent>)", e.g. "India (Asia Pacific)".
    GEOGRAPHY_OPTION = "//*[@id='{listbox}']//*[@role='option' and starts-with(normalize-space(.), '{name} (')]"

    # Each image field has its own dropzone. The number of file inputs shifts
    # after an upload, so address them by field label, not index. Match the label
    # exactly (a required one renders as "Thumbnail*"): a prefix match also hits
    # the wrapper around several image fields.
    IMAGE_FILE_INPUT = "//div[./div/*[normalize-space()='{label}' or normalize-space()='{label}*']]//input[@type='file']"
    IMAGE_PREVIEW = "//main//img[@alt='{label}']"

    # EntityRowPicker: a search box whose results render in a body portal.
    PICKER_SEARCH = "//input[@placeholder='{placeholder}']"
    PICKER_RESULT = (By.XPATH, "//button[contains(@class,'entity-row-picker') and contains(@class,'menuItem')]")
    CONNECTED_TITLE = "//section[.//h3[starts-with(normalize-space(),'{heading}')]]//*[normalize-space(text())='{title}']"

    # A chip's x button, e.g. the "Finance" tag.
    CHIP_REMOVE = FIELD_INPUT + "/preceding-sibling::span[./span[@title='{value}']]/button"

    # Messages a blocked Continue/stepper click shows under each field.
    INLINE_ERRORS = (By.XPATH, "//main//*[contains(@class,'InlineMessage-module_InlineError')]")
    # The header's save badge (DataSpaceFrontend#544): 'Unsaved changes', 'Saving…' or 'All changes saved'.
    SAVE_STATUS = (By.XPATH, "//*[normalize-space(text())='Unsaved changes' or normalize-space(text())='Saving…' or normalize-space(text())='All changes saved']")
    STEP = "//main//ol/li//button[starts-with(normalize-space(),'{label}')]"

    PICKER_EMPTY = (By.XPATH, "//*[contains(@class,'entity-row-picker') and contains(@class,'__empty')]")
    REMOVE_CONNECTED = "//button[@aria-label='Remove {title}']"
    TEXT = "//main//*[normalize-space()='{text}']"
    MAIN = (By.TAG_NAME, "main")

    CONTINUE_BUTTON = (By.XPATH, "//button[normalize-space()='Continue']")
    PREVIOUS_BUTTON = (By.XPATH, "//button[normalize-space()='Previous']")
    PUBLISH_BUTTON = "//button[normalize-space()='Publish {entity}']"
    REVIEW_NO_FILE = "//*[contains(normalize-space(text()), 'Add at least one dataset file to continue')]"
    PUBLISHED_ROW = "//table//tbody/tr[.//*[contains(normalize-space(),'{name}')]]//*[normalize-space()='Published']"

    # "People & Organisations" (use case Connect, collaborative People): one picker for people (contributors) and
    # organisations (partners or supporters, switched by a role select per row).
    PEOPLE_SEARCH = "Search people or organisations..."
    PEOPLE_HEADING = "People & Organisations"
    PICKER_ROW = "//button[contains(@class,'entity-row-picker') and contains(@class,'menuItem')][.//*[normalize-space(text())='{title}']]"
    # A connected row shows a spinner instead of its relationship select until its save lands.
    RELATIONSHIP_SELECT = ("//section[.//h3[starts-with(normalize-space(),'People & Organisations')]]"
                           "//div[contains(@class,'entity-row-picker') and contains(concat(@class,' '),'__card ')]"
                           "[.//p[normalize-space()='{title}']]//button[@role='combobox']")

    # "+ Create New Dataset" sheet (use case Connect, collaborative Content): makes a draft dataset and links it.
    NEW_DATASET_BUTTON = (By.XPATH, "//button[normalize-space()='+ Create New Dataset']")
    NEW_DATASET_SHEET = (By.XPATH, "//div[@role='dialog'][.//h2[normalize-space()='Add Dataset']]")
    NEW_DATASET_DETAILS = (By.XPATH, "//div[@role='dialog']//*[normalize-space(text())='Dataset Details']")
    NEW_DATASET_NAME = (By.XPATH, "//div[@role='dialog']//input[@name='datasetName']")
    NEW_DATASET_DESCRIPTION = (By.XPATH, "//div[@role='dialog']//textarea[@name='description']")
    NEW_DATASET_ACCESS = "//div[@role='dialog']//button[@role='radio'][.//*[normalize-space()='{text}'] or normalize-space()='{text}']"
    NEW_DATASET_FILE = (By.XPATH, "//div[@role='dialog']//input[@type='file']")
    NEW_DATASET_SAVE = (By.XPATH, "//div[@role='dialog']//button[normalize-space()='Create & Add Dataset']")
    TOAST_CONTAINING = "//*[contains(normalize-space(text()),'{text}')]"  # toasts render outside <main>
