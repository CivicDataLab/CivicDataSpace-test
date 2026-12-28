# locators/provider/update_profile_locators.py
from selenium.webdriver.common.by import By

from locators.provider.editor_wizard_locators import EditorWizardLocators as W

class UpdateProfilePageLocators:

    # ProfileShell (DataSpaceFrontend#506) renders the title as an <h1>:
    # "My Profile" for a user, "My Organization Profile" for an org.
    My_Profile_HEADING = (By.XPATH, '//h1[normalize-space()="My Profile" or normalize-space()="My Organization Profile"]')
    FIRST_NAME_INPUT = (By.XPATH, '//input[@name="firstName" or @name="name"]')
    LAST_NAME_INPUT = (By.XPATH, '//input[@name="lastName"] | //textarea[@name="description"]')
    BIO_TEXT_INPUT = (By.XPATH, '//textarea[@name="bio"] | //textarea[@name="description"]')
    SAVE_BUTTON = (By.XPATH, '//button[normalize-space()="Save changes"]')
    SAVED_TOAST = (By.XPATH, '//*[text()[contains(., "updated successfully")]]')
    # The browser's own message when the request never reached the API (a dev blip).
    FETCH_FAILED_TOAST = (By.XPATH, '//*[text()[contains(., "Failed to fetch")]]')
    # ProfilePictureField: a picked file previews as a blob: <img> beside the input.
    PICTURE_SAVED = (By.XPATH, '//input[@id="profile-picture" or @id="organization-logo"]/../..//img[not(starts-with(@src, "blob:"))]')
    PICTURE_PREVIEW = (By.XPATH, '//input[@id="profile-picture" or @id="organization-logo"]/../..//img[starts-with(@src, "blob:")]')

    # ─── Fields Used for Value Retrieval / Assertions ──────────────────────────
    GET_FIRST_NAME_INPUT = (By.XPATH, '//input[@name="firstName" or @name="name"]')
    GET_LAST_NAME_INPUT = (By.XPATH, '//input[@name="lastName"] | //textarea[@name="description"]')
    GET_BIO_TEXT_INPUT = (By.XPATH, '//textarea[@name="bio"] | //textarea[@name="description"]')

    # Any profile field by its name (firstName, location, githubProfile, ...).
    FIELD = "//main//*[(self::input or self::textarea) and @name='{name}']"
    # The organization type is a button-style select, labelled "Organization Type".
    ORG_TYPE_SELECT = (By.XPATH, W.SELECT_BY_LABEL.format(label="Organization Type"))
    CHANGE_PASSWORD_BUTTON = (By.XPATH, '//main//button[normalize-space()="Change password"]')
    # Keycloak's update-password form (kc_action=UPDATE_PASSWORD, DataSpaceFrontend#534).
    KC_NEW_PASSWORD_INPUT = (By.XPATH, '//input[@name="password-new"]')
    ERROR_TOAST = (By.XPATH, '//*[text()[starts-with(normalize-space(.), "Error")]]')
