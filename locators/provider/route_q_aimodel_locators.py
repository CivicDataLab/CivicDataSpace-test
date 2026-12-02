# locators/provider/route_q_aimodel_locators.py
#
# AI model version sheet: the access method form's key location, the sheet's
# Primary controls, the version row badge, and the Review & Publish items.

from selenium.webdriver.common.by import By


class RouteQAiModelLocators:
    KEY_LOCATION_SELECT = (By.XPATH, "//input[@name='apiAuthHeaderName']/following::button[@role='combobox'][1]")
    SHEET_PRIMARY_INPUT = (By.XPATH, "//*[@role='dialog']//label[normalize-space()='Set as Primary Version']/preceding::button[@role='checkbox'][1]")
    VERSION_ROW_PRIMARY = "//main//*[normalize-space()='Version {name}']/parent::div//*[normalize-space()='Primary']"
    VERSION_ROW_STAGE = "//main//*[normalize-space()='Version {name}']/parent::div"
    SHEET_ACCESS_ROW_PRIMARY = "//*[@role='dialog']//*[contains(normalize-space(text()),'{name}')]/ancestor::div[contains(@class,'justify-between')][1]//*[normalize-space()='Primary']"
    FIX_BUTTONS = (By.XPATH, "//main//button[normalize-space()='Fix']")
    PUBLISH_BTN = (By.XPATH, "//main//button[normalize-space()='Publish AI Model' or normalize-space()='Unpublish']")
    REVIEW_ACTION = "//main//button[@aria-label='{label}']"
    MODEL_WEBSITE = (By.XPATH, "//input[@name='modelWebsite']")
