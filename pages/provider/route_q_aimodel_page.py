# pages/provider/route_q_aimodel_page.py
#
# Access method form fields on an existing version, the version sheet's own
# fields, and the Review & Publish items. Acts; assertions live in the tests.

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC

from locators.provider.ai_models_locators import AiModelsLocators as L
from locators.provider.route_q_aimodel_locators import RouteQAiModelLocators as Q
from pages.provider.route_n_aimodel_actions_page import RouteNAiModelActionsPage


class RouteQAiModelPage(RouteNAiModelActionsPage):

    def open_version_sheet_of(self, name: str):
        """Edit Version for a version that may have no Custom API method yet (open_version waits for the test input)."""
        self.click_until((By.XPATH, L.EDIT_VERSION_BTN.format(name=name)), EC.visibility_of_element_located(L.EDIT_VERSION_TITLE),
                         message=f"Edit Version {name} never opened its sheet")
        return self

    def open_new_access_form(self, provider: str):
        """In the open version sheet, press Add Access Method and pick the provider type."""
        self.click_until(L.ADD_ACCESS_METHOD_BTN, EC.visibility_of_element_located(L.ACCESS_NAME_INPUT),
                         message="Add Access Method never showed its form")
        self.pick_sheet_option(L.PROVIDER_TYPE_SELECT, provider)
        return self

    def fill_access_form(self, fields: dict, auth=None, key_location=None):
        if auth is not None:
            self.pick_sheet_option(L.AUTH_TYPE_SELECT, auth)
        if key_location is not None:
            self.pick_sheet_option(Q.KEY_LOCATION_SELECT, key_location)
        for name, value in fields.items():
            self.fill_sheet_field(name, value)
        return self

    def submit_access_form(self):
        """Press Add Access Method on the form and wait for it to close."""
        self.press_add_access_method()
        self.wait_with_timeout(45).until(EC.invisibility_of_element_located(L.ACCESS_NAME_INPUT),
                                         message="The access method form never closed after Add Access Method")
        return self

    def add_access_method(self, provider: str, fields: dict, auth=None, key_location=None):
        self.open_new_access_form(provider).fill_access_form(fields, auth=auth, key_location=key_location)
        return self.submit_access_form()

    def sheet_primary_state(self) -> tuple[bool, bool]:
        """(checked, enabled) of Set as Primary Version."""
        box = self.driver.find_element(*Q.SHEET_PRIMARY_INPUT)
        return box.get_attribute("aria-checked") == "true", box.get_attribute("disabled") is None

    def toggle_sheet_primary(self):
        self.driver.execute_script("arguments[0].click();", self.find(Q.SHEET_PRIMARY_INPUT))
        return self

    def clear_version_name(self):
        import platform
        from selenium.webdriver import Keys
        field = self.find(L.VERSION_NAME_INPUT)
        field.click()
        field.send_keys(Keys.COMMAND if platform.system() == "Darwin" else Keys.CONTROL, "a")
        field.send_keys(Keys.BACKSPACE)
        return self

    def set_version(self, name=None, lifecycle=None):
        if name is not None:
            self.clear_and_type(L.VERSION_NAME_INPUT, name)
        if lifecycle is not None:
            self.pick_sheet_option(L.LIFECYCLE_SELECT, lifecycle)
        return self

    def access_method_has_primary(self, name: str, timeout: int = 5) -> bool:
        return self.is_visible((By.XPATH, Q.SHEET_ACCESS_ROW_PRIMARY.format(name=name)), timeout=timeout)

    def version_row_text(self, name: str) -> str:
        return self.find((By.XPATH, Q.VERSION_ROW_STAGE.format(name=name))).text

    def version_row_has_primary(self, name: str, timeout: int = 5) -> bool:
        return self.is_visible((By.XPATH, Q.VERSION_ROW_PRIMARY.format(name=name)), timeout=timeout)

    def press_fix(self, index: int = 0):
        self.driver.execute_script("arguments[0].click();", self.finds(Q.FIX_BUTTONS)[index])
        return self

    def fix_count(self) -> int:
        return len(self.driver.find_elements(*Q.FIX_BUTTONS))

    def press_review_action(self, label: str):
        self.driver.execute_script("arguments[0].click();", self.find((By.XPATH, Q.REVIEW_ACTION.format(label=label))))
        return self

    def publish_enabled(self) -> bool:
        btn = self.find(Q.PUBLISH_BTN)
        return btn.is_enabled() and btn.get_attribute("aria-disabled") != "true"

    def enter_website_and_leave(self, url: str):
        from selenium.webdriver import Keys
        self.clear_and_type(Q.MODEL_WEBSITE, url)
        self.find(Q.MODEL_WEBSITE).send_keys(Keys.TAB)
        return self
