# locators/provider/create_collaborative_locators.py
#
# Collaborative-only fields. Shared wizard parts: EditorWizardLocators.

from selenium.webdriver.common.by import By
from locators.provider.editor_wizard_locators import EditorWizardLocators as W


class CreateCollaborativeLocators:
    """/collaboratives/edit/<id>/{about,people,content,publish}"""

    COLLABORATIVE_NAME_INPUT = (By.XPATH, "//input[@name='title']")
    DESCRIPTION_INPUT = (By.XPATH, "//div[contains(@class, 'ql-editor') and @contenteditable='true']")
    SLUG_INPUT = (By.XPATH, "//input[@name='slug']")
    PUBLIC_ADDRESS = (By.XPATH, "//main//*[starts-with(normalize-space(),'Public address:')]")
    PLATFORM_URL_INPUT = (By.XPATH, "//input[@name='platformUrl']")

    # Read by tests/test_pill_locators.py to keep chip getters field-scoped.
    SECTOR_CHIPS = (By.XPATH, W.FIELD_CHIPS.format(label="Sectors"))
    SDG_GOALS_CHIPS = (By.XPATH, W.FIELD_CHIPS.format(label="SDG Goals"))
    TAG_CHIPS = (By.XPATH, W.FIELD_CHIPS.format(label="Tags"))
    GEOGRAPHY_CHIPS = (By.XPATH, W.FIELD_CHIPS.format(label="Geography"))

    CREATE_NEW_USECASE = (By.XPATH, "//button[normalize-space()='+ Create New Use Case']")

    # Content step. Either one "Resources" card (DataSpaceFrontend#604) or the Datasets and Use Cases cards it replaces.
    RESOURCES_CARD = (By.XPATH, "//main//*[self::h2 or self::h3][normalize-space()='Resources']")
    CONTENT_CARD = (By.XPATH, RESOURCES_CARD[1] + " | //main//h3[starts-with(normalize-space(),'Datasets')]")
    RESOURCE_SEARCH = "Search resources by name..."
    OLD_SEARCH = {"Datasets": "Search published datasets...", "Use Cases": "Search published Use Cases..."}
    SEARCH_RESULT = "//button[not(starts-with(@aria-label,'Remove '))][.//*[normalize-space(text())='{title}']]"
    # A connected row belongs to the group heading nearest above it.
    GROUPS = ("Datasets", "Use Cases", "Publications", "Events")
    _ANY_GROUP = " or ".join(f"normalize-space(text())='{g}'" for g in GROUPS)
    CONNECTED_IN_GROUP = ("//main//*[normalize-space(text())='{title}'][not(ancestor-or-self::button)]"
                          "[preceding::*[" + _ANY_GROUP + "][1][normalize-space(text())='{heading}']]")

    ADD_RESOURCE = (By.XPATH, "//main//button[normalize-space()='Add Resource' or normalize-space()='+ Add Resource']")
    CHOOSER = (By.XPATH, "//div[@role='dialog'][.//h2[normalize-space()='Add Resource']]")
    CHOICE = CHOOSER[1] + "//button[starts-with(normalize-space(),'{name}')]"  # its text goes on with a helper line
