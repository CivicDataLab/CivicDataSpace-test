# pages/provider/route_s_aimodel_page.py
#
# AI model wizard: filling every Review requirement, publishing from Review,
# the layout's header title edit, and the Model Type select. Acts; tests assert.

from selenium.webdriver import Keys
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC

from locators.provider.route_q_aimodel_locators import RouteQAiModelLocators as Q
from locators.provider.route_s_locators import RouteSAiModelLocators as S
from pages.provider.route_q_aimodel_page import RouteQAiModelPage


class RouteSAiModelPage(RouteQAiModelPage):

    def fill_required_information(self, name: str, sector: str):
        """Everything Review & Publish asks of Model Information, in the order 202g proves."""
        self.go_to_details()
        self.enter_model_name(name)
        self.select_domain("Agriculture")
        self.wait_for_autosave()
        self.enter_description("zz-auto description of a model that is never called")
        self.enter_intended_use("zz-auto intended use")
        self.select_sectors([sector])
        self.select_languages(["English"])
        self.select_usage_license("MIT License")
        self.wait_for_autosave()
        return self

    def press_publish_model(self):
        """Press Publish AI Model (or Unpublish) on Review & Publish."""
        self.driver.execute_script("arguments[0].click();", self.wait.until(EC.presence_of_element_located(Q.PUBLISH_BTN)))
        return self

    def publish_button_label(self) -> str:
        return self.find(Q.PUBLISH_BTN).text.strip()

    def set_model_type(self, label: str):
        return self.choose_select_option((By.XPATH, S.MODEL_TYPE_SELECT), label)

    def model_type_shown(self) -> str:
        return self.find((By.XPATH, S.MODEL_TYPE_SELECT)).text.strip()

    def header_title(self) -> str:
        return self.find(S.HEADER_TITLE).text.strip()

    def edit_header_title(self, title: str, save_with_button: bool = True):
        self.click_until(S.EDIT_TITLE, EC.visibility_of_element_located(S.TITLE_INPUT), message="Edit title never opened the title field")
        self.clear_and_type(S.TITLE_INPUT, title)
        if save_with_button:
            self.driver.execute_script("arguments[0].click();",
                                       self.find((By.XPATH, "//input[@name='aiModelTitle']/following::button[normalize-space()='Save'][1]")))
        else:
            self.find(S.TITLE_INPUT).send_keys(Keys.TAB)
        return self
