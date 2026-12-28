# pages/provider/create_collaborative_page.py

import re
import sys

from selenium.webdriver import Keys
from selenium.webdriver.support import expected_conditions as EC
from pages.provider.editor_wizard_page import EditorWizardPage
from locators.provider.create_collaborative_locators import CreateCollaborativeLocators as L


class CreateCollaborativePage(EditorWizardPage):
    """Collaborative wizard: About -> People -> Content -> Review & Publish."""

    DRAFT_FIELD = L.PLATFORM_URL_INPUT  # an optional text field, for type_without_leaving

    ENTITY = "Collaborative"

    def edit_collaborative_name(self, name: str):
        self.clear_and_type(L.COLLABORATIVE_NAME_INPUT, name)
        self.wait_for_autosave()
        return self

    def enter_description(self, text: str):
        self.type_into_rich_editor(L.DESCRIPTION_INPUT, text)
        return self

    def enter_platform_url(self, url: str):
        self.clear_and_type(L.PLATFORM_URL_INPUT, url)
        self.wait_for_autosave()
        return self

    def upload_cover_image(self, path_to_file: str):
        return self.upload_image("Cover Image", path_to_file)

    def upload_logo(self, path_to_file: str):
        return self.upload_image("Logo", path_to_file)

    def connect_first_usecase(self) -> str:
        return self.connect_first("Search published Use Cases...", "Use Cases")

    def get_collaborative_name_value(self) -> str:
        return self.find(L.COLLABORATIVE_NAME_INPUT).get_attribute("value")

    def get_description_value(self) -> str:
        return self.find(L.DESCRIPTION_INPUT).text.strip()

    def get_platform_url_value(self) -> str:
        return self.find(L.PLATFORM_URL_INPUT).get_attribute("value")

    def enter_slug(self, slug: str):
        # The field slugifies as you type, so clear_and_type's read-back check can't apply.
        field = self.wait.until(EC.element_to_be_clickable(L.SLUG_INPUT))
        self.driver.execute_script("arguments[0].scrollIntoView({block:'center'});", field)
        field.click()
        field.send_keys(Keys.COMMAND if sys.platform == "darwin" else Keys.CONTROL, "a")
        field.send_keys(Keys.BACKSPACE, slug, Keys.TAB)
        self.wait_for_autosave()
        return self

    def get_slug_value(self) -> str:
        return self.find(L.SLUG_INPUT).get_attribute("value")

    def get_public_address(self) -> str:
        return self.find(L.PUBLIC_ADDRESS).text.replace("Public address:", "").strip()

    def get_platform_url_validation_message(self) -> str:
        return self.find(L.PLATFORM_URL_INPUT).get_attribute("validationMessage")

    def create_new_usecase(self) -> str:
        """'+ Create New Use Case' on the Content step; returns the id in the builder URL it opens.

        One attempt only: a repeated click would create a second use case.
        """
        found = self.click_until(
            L.CREATE_NEW_USECASE, lambda d: re.search(r"/usecases/edit/(\d+)/builder", d.current_url),
            attempts=1, wait_each=45, message="'+ Create New Use Case' never opened a use case builder")
        return found.group(1)
