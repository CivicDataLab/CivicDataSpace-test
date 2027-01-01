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
    # Groups of connected items, and the chips that narrow a search to one of them
    GROUPS = ("Datasets", "Use Cases", "Publications", "Events")
    GROUP = "//main//section[./h4[normalize-space()='{heading}']]"
    CONNECTED_IN_GROUP = GROUP + "//li//*[normalize-space(text())='{title}'][not(ancestor-or-self::button)]"
    CHIP = "//main//button[@aria-pressed][normalize-space()='{name}']"

    ADD_RESOURCE = (By.XPATH, "//main//button[normalize-space()='Add Resource' or normalize-space()='+ Add Resource']")
    CHOOSER = (By.XPATH, "//div[@role='dialog'][.//h2[normalize-space()='Add Resource']]")
    CHOICE = CHOOSER[1] + "//button[starts-with(normalize-space(),'{name}')]"  # its text goes on with a helper line

    # Any drawer of the Resources card
    DRAWER = (By.XPATH, "//div[@role='dialog']")
    DRAWER_HEADING = (By.XPATH, DRAWER[1] + "//h2[not(ancestor::*[@class='sr-only'])]")  # the first h2 is for screen readers
    DRAWER_BUTTON = DRAWER[1] + "//button[normalize-space()='{label}']"
    DRAWER_FILE = (By.XPATH, DRAWER[1] + "//input[@type='file']")
    # its Create Use Case form
    DRAWER_USECASE_TITLE = (By.XPATH, DRAWER[1] + "//input[@name='useCaseTitle']")
    DRAWER_EDITOR = (By.XPATH, DRAWER[1] + "//div[contains(@class,'ql-editor') and @contenteditable='true']")
    DRAWER_FOUND_LIST = (By.XPATH, DRAWER[1] + "//ul[@aria-label='Datasets found']")
    DRAWER_FOUND = DRAWER_FOUND_LIST[1] + "//button[.//*[normalize-space(text())='{title}']]"

    # Only for tests of the Resources card itself
    RESOURCE_SEARCH_INPUT = (By.XPATH, f"//main//input[@placeholder='{RESOURCE_SEARCH}']")
    RESULT_TITLES = "//ul[@aria-label='Matching resources']//button//*[contains(normalize-space(text()),'{text}')]"
    REMOVE_ANY = (By.XPATH, "//main//button[starts-with(@aria-label,'Remove ')]")
    CARD_BOX = (By.ID, "resources")
    DRAWER_TITLED = DRAWER[1] + "[.//h2[normalize-space()='{title}']]"
    DRAWER_PUBLICATION_TITLE = (By.XPATH, DRAWER[1] + "//input[@name='publicationTitle']")
    DRAWER_PUBLICATION_DESCRIPTION = (By.XPATH, DRAWER[1] + "//textarea[@name='publicationDescription']")
