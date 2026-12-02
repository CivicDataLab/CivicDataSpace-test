# locators/provider/route_n_aimodel_actions_locators.py
#
# Row actions on /aimodels/edit/<id>/versions: edit and remove for versions and
# access methods, the access form's save, and the remove confirmation.

from selenium.webdriver.common.by import By


class RouteNAiModelActionsLocators:
    EDIT_ACCESS_BTN = "//*[@role='dialog']//button[normalize-space()='Edit access method {n}']"
    REMOVE_ACCESS_BTN = "//*[@role='dialog']//button[normalize-space()='Remove access method {n}']"
    REMOVE_VERSION_BTN = "//main//button[normalize-space()='Remove Version {name}']"
    SAVE_ACCESS_BTN = (By.XPATH, "(//*[@role='dialog']//button[normalize-space()='Save Access Method'])[last()]")
    PRIMARY_CHECKBOX = (By.XPATH, "//*[@role='dialog']//*[normalize-space(text())='Set as Primary access method']")
    CONFIRM_DIALOG = (By.XPATH, "//*[@role='alertdialog']")
    CONFIRM_REMOVE = (By.XPATH, "//*[@role='alertdialog']//button[normalize-space()='Remove']")
    CONFIRM_CANCEL = (By.XPATH, "//*[@role='alertdialog']//button[normalize-space()='Cancel']")
    CONFIRM_TEXT = (By.XPATH, "//*[@role='alertdialog']")
