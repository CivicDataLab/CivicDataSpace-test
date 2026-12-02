# locators/provider/route_o_locators.py
#
# Row-level actions of the opub-ui FileCard / block rows in the dashboard editors.

from selenium.webdriver.common.by import By


class RouteOLocators:
    # A publication Files-step row: arrows beside a FileCard (name in <p>, Delete asks to confirm).
    BLOCK_TITLES = (By.XPATH, "//main//article//p[@id=ancestor::article[1]/@aria-labelledby]")
    BLOCK_ROW = "//main//div[contains(@class,'items-start')][.//article//p[normalize-space()='{title}']]"
    MOVE = BLOCK_ROW + "//button[@aria-label='{direction}' or .//*[normalize-space()='{direction}']]"
    DELETE = "//main//article[.//p[normalize-space()='{title}']]//button[normalize-space()='Delete']"
    CONFIRM_DELETE = (By.XPATH, "//*[@role='alertdialog']//button[normalize-space()='Delete File']")


class RouteOVersionLocators:
    # AI model Versions step: icon buttons whose visible text is the action name.
    BY_LABEL = "//main//button[contains(normalize-space(.),'{label}')] | //*[@role='dialog']//button[contains(normalize-space(.),'{label}')]"
    ALERT = (By.XPATH, "//*[@role='alertdialog']")
    ALERT_BUTTON = "//*[@role='alertdialog']//button[normalize-space()='{label}']"
    LISTED_VERSION = "//main//button[contains(normalize-space(.),'Remove Version {version}')]"
