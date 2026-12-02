# locators/provider/route_s_locators.py
#
# Publication Files step: a block's description box and rename field.

from selenium.webdriver.common.by import By

from locators.provider.route_o_locators import RouteOLocators as O


class RouteSLocators:
    DESCRIPTION = O.BLOCK_ROW + "//*[@name='blockDescription']"
    RENAME = "//main//article[.//p[normalize-space()='{title}']]//button[normalize-space()='Rename']"
    NAME_INPUT = "//main//article[.//p[normalize-space()='{title}']]//input[@name='fileName']"


class RouteSAiModelLocators:
    MODEL_TYPE_SELECT = "//button[@id=//label[normalize-space()='Model Type']/@for]"
    EDIT_TITLE = (By.XPATH, "//button[@aria-label='Edit title']")
    TITLE_INPUT = (By.XPATH, "//input[@name='aiModelTitle']")
    HEADER_TITLE = (By.XPATH, "//main//*[self::h1 or self::h2 or self::p or self::span][@title and ancestor::div[.//button[@aria-label='Edit title']]]")
