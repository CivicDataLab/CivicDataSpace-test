# pages/provider/create_collaborative_page.py

import re
import sys

from selenium.webdriver import Keys
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from pages.provider.editor_wizard_page import EditorWizardPage
from locators.provider.create_collaborative_locators import CreateCollaborativeLocators as L
from locators.provider.editor_wizard_locators import EditorWizardLocators as W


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

    # ─── Content step: one Resources card, or the two cards it replaces ─────────

    def has_resources_card(self) -> bool:
        """True on the single Resources card, False on the Datasets and Use Cases cards."""
        self.wait_with_timeout(30).until(
            EC.presence_of_element_located(L.CONTENT_CARD), message="The Content step showed no card")
        return bool(self.present_now(L.RESOURCES_CARD))

    def connect_item(self, heading: str, title: str):
        """Search for the published item called `title`, pick it, and wait until it shows under `heading`."""
        self.search_picker(L.RESOURCE_SEARCH if self.has_resources_card() else L.OLD_SEARCH[heading], title)
        result = (By.XPATH, L.SEARCH_RESULT.format(title=title))
        self.wait_with_timeout(30).until(
            EC.element_to_be_clickable(result), message=f"The search never offered {title!r}")
        self.click_until(result, lambda d: self.is_connected(heading, title, timeout=1),
                         message=f"{title!r} never showed as connected under {heading}")
        self.wait_until_saved()  # the row shows before its save lands; a reload now would lose it
        return self

    def is_connected(self, heading: str, title: str, timeout: int = 10) -> bool:
        if heading in L.GROUPS and self.has_resources_card():
            return self.is_visible((By.XPATH, L.CONNECTED_IN_GROUP.format(heading=heading, title=title)), timeout)
        return super().is_connected(heading, title, timeout)

    def open_resource_chooser(self):
        self.click_until(L.ADD_RESOURCE, EC.visibility_of_element_located(L.CHOOSER),
                         message="Add Resource never opened its list of choices")
        return self

    def choose_resource(self, name: str):
        """Add Resource, then the choice called `name`, e.g. "Create Dataset"."""
        self.open_resource_chooser()
        self.click_until((By.XPATH, L.CHOICE.format(name=name)), self.gone(L.CHOOSER),
                         message=f"{name!r} never left the list of choices")
        return self

    def open_new_dataset_sheet(self):
        if not self.has_resources_card():
            return super().open_new_dataset_sheet()
        self.choose_resource("Create Dataset")
        self.find(W.NEW_DATASET_SAVE)
        return self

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
