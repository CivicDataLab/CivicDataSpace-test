# pages/provider/route_n_aimodel_actions_page.py
#
# Edit and remove actions on the AI model Versions step. Acts; assertions live in the tests.

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC

from locators.provider.ai_models_locators import AiModelsLocators as L
from locators.provider.route_n_aimodel_actions_locators import RouteNAiModelActionsLocators as A
from pages.provider.create_ai_model_page import CreateAiModelPage


class RouteNAiModelActionsPage(CreateAiModelPage):

    def reload_versions(self):
        self.driver.refresh()
        self.wait.until(EC.visibility_of_element_located(L.ADD_VERSION_BTN))
        return self

    def edit_access_method(self, n: int, name=None, model_id=None, endpoint_url=None, auth=None, primary=False):
        """Press Edit on access method n of the open version, change the given fields, press Save Access Method."""
        self.click_until((By.XPATH, A.EDIT_ACCESS_BTN.format(n=n)), EC.visibility_of_element_located(L.ACCESS_NAME_INPUT),
                         message=f"Edit access method {n} never opened its form")
        if name is not None:
            self.clear_and_type(L.ACCESS_NAME_INPUT, name)
        if model_id is not None:
            self.clear_and_type(L.PROVIDER_MODEL_ID_INPUT, model_id)
        if endpoint_url is not None:
            self.clear_and_type(L.API_ENDPOINT_INPUT, endpoint_url)
        if auth is not None:
            self.pick_sheet_option(L.AUTH_TYPE_SELECT, auth)
        if primary:
            self.driver.execute_script("arguments[0].click();", self.find(A.PRIMARY_CHECKBOX))
        self.driver.execute_script("arguments[0].click();", self.find(A.SAVE_ACCESS_BTN))
        return self

    def press_remove_access_method(self, n: int):
        self.click_until((By.XPATH, A.REMOVE_ACCESS_BTN.format(n=n)), EC.visibility_of_element_located(A.CONFIRM_DIALOG),
                         message=f"Remove access method {n} never asked for confirmation")
        return self

    def press_remove_version(self, name: str):
        self.click_until((By.XPATH, A.REMOVE_VERSION_BTN.format(name=name)), EC.visibility_of_element_located(A.CONFIRM_DIALOG),
                         message=f"Remove Version {name} never asked for confirmation")
        return self

    def confirmation_text(self) -> str:
        return self.find(A.CONFIRM_TEXT).text

    def confirm_remove(self):
        self.click_until(A.CONFIRM_REMOVE, EC.invisibility_of_element_located(A.CONFIRM_DIALOG),
                         message="The Remove confirmation never closed")
        return self

    def cancel_remove(self):
        self.click_until(A.CONFIRM_CANCEL, EC.invisibility_of_element_located(A.CONFIRM_DIALOG),
                         message="The Cancel of the Remove confirmation never closed it")
        return self
