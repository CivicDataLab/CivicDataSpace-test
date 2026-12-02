# pages/provider/create_dataset_page.py

import os

from selenium.webdriver import Keys
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException
from pages.provider.editor_wizard_page import EditorWizardPage
from locators.provider.create_dataset_locators import CreateDatasetLocators as L
from locators.provider.editor_wizard_locators import EditorWizardLocators as W


class CreateDatasetPage(EditorWizardPage):
    """Dataset wizard: Data Files (Prompt Files) -> Metadata -> Review & Publish."""

    DRAFT_FIELD = (By.XPATH, L.SOURCE_INPUT)  # an optional text field, for type_without_leaving

    ENTITY = "Dataset"

    def is_form_visible(self) -> bool:
        return bool(self.wait.until(EC.visibility_of_element_located((By.XPATH, L.TAB_METADATA))))

    # ---- Steps ----
    def _go_to_step(self, label: str, segment: str):
        self.wait_until_saved()
        self.click_until(
            (By.XPATH, L.STEP_BUTTON.format(label=label)),
            lambda d: f"/edit/{segment}" in d.current_url,
            message=f"The '{label}' step never opened",
        )
        return self

    def fill_platform(self, platform: str, url: str):
        """Data Files > Public Platform: pick `platform` and paste `url`, without pressing Generate."""
        self.click_until((By.XPATH, L.PUBLIC_PLATFORM_TAB), EC.visibility_of_element_located((By.XPATH, L.PLATFORM_SELECT)),
                         message="The Public Platform tab never showed the platform select")
        self.choose_select_option((By.XPATH, L.PLATFORM_SELECT), platform)
        self.clear_and_type((By.XPATH, L.PLATFORM_URL_INPUT), url)
        return self

    def import_from_platform(self, platform: str, url: str) -> str:
        """Data Files > Public Platform: pick `platform`, paste `url`, Generate.

        Generate creates a new dataset and opens its Data Files step; returns that id.
        """
        before = self.driver.current_url
        self.fill_platform(platform, url)
        self.wait.until(EC.element_to_be_clickable((By.XPATH, L.GENERATE_BUTTON))).click()
        self.wait_with_timeout(45).until(lambda d: d.current_url != before and "/edit/resources" in d.current_url,
                                         message=f"Generate did not open a new dataset for {url}")
        return self.driver.current_url.split("/dataset/")[1].split("/")[0]

    def press_upload_method_tab(self, tab: str):
        """Click the 'File Upload' or 'Public Platform' tab; a confirm may open instead of switching."""
        locator = L.FILE_UPLOAD_TAB if tab == "File Upload" else L.PUBLIC_PLATFORM_TAB
        self.wait.until(EC.element_to_be_clickable((By.XPATH, locator))).click()
        return self

    def switch_dialog_text(self, timeout: int = 5) -> str:
        """Text of the 'Change upload method?' confirm, or '' when it did not open."""
        try:
            return self.wait_with_timeout(timeout).until(
                EC.visibility_of_element_located((By.XPATH, L.SWITCH_DIALOG))).text
        except TimeoutException:
            return ""

    def answer_switch_dialog(self, label: str):
        self.wait.until(EC.element_to_be_clickable((By.XPATH, L.SWITCH_DIALOG_BUTTON.format(label=label)))).click()
        self.wait_with_timeout(10).until(EC.invisibility_of_element_located((By.XPATH, L.SWITCH_DIALOG)))
        return self

    def is_platform_tab_shown(self, timeout: int = 5) -> bool:
        return self.is_visible((By.XPATH, L.PLATFORM_URL_INPUT), timeout) or self.is_visible((By.XPATH, L.PLATFORM_SELECT), timeout)

    def is_platform_reset(self) -> bool:
        """The platform select is back at its placeholder and no URL input shows."""
        return (self.is_visible((By.XPATH, L.PLATFORM_SELECT), 5)
                and not self.is_visible((By.XPATH, L.PLATFORM_URL_INPUT), 1))

    def get_platform_url(self) -> str:
        return self.find((By.XPATH, L.PLATFORM_URL_INPUT)).get_attribute("value")

    def toast_shown(self, text: str, timeout: int = 10) -> bool:
        try:
            self.wait_with_timeout(timeout).until(EC.visibility_of_any_elements_located((By.XPATH, L.TOAST.format(text=text))))
            return True
        except TimeoutException:
            return False

    def file_listed(self, text: str, timeout: int = 15) -> bool:
        # The file list renders twice (one copy hidden), so any visible match counts.
        try:
            self.wait_with_timeout(timeout).until(EC.visibility_of_any_elements_located((By.XPATH, L.FILE_ROW_TEXT.format(text=text))))
            return True
        except TimeoutException:
            return False

    def go_to_metadata_tab(self):
        self._go_to_step("Metadata", "metadata")
        # The list row is found by this name after publishing.
        self._dataset_name = self.wait.until(
            EC.visibility_of_element_located((By.XPATH, L.TITLE_INPUT))
        ).get_attribute("value")
        return self

    def go_to_datafiles_tab(self):
        return self._go_to_step("Data Files", "resources")

    def go_to_prompt_files_tab(self):
        return self._go_to_step("Prompt Files", "resources")

    def go_to_publish_tab(self):
        return self._go_to_step("Review & Publish", "publish")

    # ---- Metadata ----
    def enter_title(self, title: str):
        self.clear_and_type((By.XPATH, L.TITLE_INPUT), title)
        self.wait_for_autosave()
        return self

    def enter_description(self, text: str):
        self.type_into_rich_editor((By.XPATH, L.DESCRIPTION), text)
        return self

    def select_sectors(self, items: list[str]):
        return self.select_field_options("Sector", items)

    def enter_date_created(self, date_keys: str):
        self.find((By.XPATH, L.DATE_CREATED_INPUT)).send_keys(date_keys)
        self.wait_for_autosave()
        return self

    def enter_source_website(self, url: str):
        self.clear_and_type((By.XPATH, L.SOURCE_INPUT), url)
        self.wait_for_autosave()
        return self

    def set_title(self, title: str):
        self.clear_and_type((By.XPATH, L.TITLE_INPUT), title)
        self.wait_for_autosave()
        return self

    def get_title_value(self) -> str:
        return self.wait.until(EC.visibility_of_element_located((By.XPATH, L.TITLE_INPUT))).get_attribute("value")

    def get_description_counter(self) -> str:
        return self.find((By.XPATH, L.DESCRIPTION_COUNTER)).text.strip()

    def get_access_types(self) -> dict:
        """{value: {"checked", "disabled", "title"}} for each access type card."""
        return {
            r.get_attribute("value"): {
                "checked": r.get_attribute("aria-checked") == "true",
                "disabled": not r.is_enabled(),
                "title": r.get_attribute("title") or "",
            }
            for r in self.finds((By.XPATH, L.ACCESS_TYPE_RADIOS))
        }

    def get_license_options(self) -> list[str]:
        return self.get_select_options((By.XPATH, L.LICENSE_SELECT))

    def select_license(self, license_text: str):
        self.choose_select_option((By.XPATH, L.LICENSE_SELECT), license_text)
        self.wait_for_autosave(trigger_blur=False)
        return self

    # Prompt datasets only
    def select_task_type(self, value: str):
        return self.select_field_options("Task Type", [value])

    def select_domain(self, value: str):
        return self.select_field_options("Domain", [value])

    def select_target_languages(self, items: list[str]):
        return self.select_field_options("Target Languages", items)

    def select_target_model_types(self, items: list[str]):
        return self.select_field_options("Target Model Types", items)

    def get_prompt_field_options(self, label: str) -> list[str]:
        """Every option the prompt field labelled `label` offers, e.g. 'Task Type'."""
        select = (By.XPATH, W.SELECT_BY_LABEL.format(label=label))
        if self.driver.find_elements(*select):  # Prompt Format is a button-style select
            return self.get_select_options(select)
        return self.get_combobox_options((By.XPATH, W.FIELD_INPUT.format(label=label)))

    # ---- Files ----
    def _upload(self, path: str) -> str:
        """Upload a file and wait until its card lists it. Returns the file name."""
        filename = os.path.basename(path)
        self.wait.until(EC.presence_of_element_located((By.XPATH, L.DATAFILES_INPUT))).send_keys(path)
        # Wait on this file's card: the list re-renders while uploads land.
        self.wait_with_timeout(60).until(
            EC.presence_of_element_located((By.XPATH, L.UPLOADED_FILE_NAME.format(name=filename))),
            message=f"Timed out waiting for '{filename}' to finish uploading",
        )
        self.wait_until_saved()
        return filename

    def send_files(self, *paths: str):
        """Hand files to the upload input without waiting for any card (rejected types)."""
        self.wait.until(EC.presence_of_element_located((By.XPATH, L.DATAFILES_INPUT))).send_keys("\n".join(paths))
        return self

    def upload_datafiles(self, *paths: str):
        """Upload several files in one pick and wait for every card."""
        self.send_files(*paths)
        for path in paths:
            self.wait_with_timeout(60).until(
                EC.presence_of_element_located((By.XPATH, L.UPLOADED_FILE_NAME.format(name=os.path.basename(path)))),
                message=f"Timed out waiting for '{os.path.basename(path)}' to finish uploading",
            )
        self.wait_until_saved()
        return self

    def delete_file(self, name: str):
        self.wait_until_saved()
        self.click_until(
            (By.XPATH, L.DELETE_FILE_BUTTON.format(name=name)),
            EC.element_to_be_clickable((By.XPATH, L.CONFIRM_DELETE_FILE)),
            message=f"Delete never asked to confirm removing '{name}'",
        ).click()
        self.wait_with_timeout(30).until(
            EC.invisibility_of_element_located((By.XPATH, L.UPLOADED_FILE_NAME.format(name=name))),
            message=f"'{name}' was still listed after deleting it",
        )
        self.wait_until_saved()
        return self

    def open_file_details(self, name: str):
        self.click_until(
            (By.XPATH, L.VIEW_FILE_BUTTON.format(name=name)),
            EC.visibility_of_element_located((By.XPATH, L.PROMPT_FILE_SHEET)),
            message=f"'View' never opened the details of '{name}'",
        )
        return self

    def select_prompt_format(self, value: str):
        return self.choose_select_option((By.XPATH, L.PROMPT_FORMAT_SELECT), value)

    def get_prompt_format(self) -> str:
        return self.find((By.XPATH, L.PROMPT_FORMAT_SELECT)).text.strip()

    def upload_datafile(self, path: str):
        self._upload(path)
        return self

    upload_prompt_file = upload_datafile

    def upload_prompt_file_and_open(self, path: str):
        """Upload a prompt file and open its details sheet (where Prompt Format lives)."""
        filename = self._upload(path)
        self.click_until(
            (By.XPATH, L.VIEW_FILE_BUTTON.format(name=filename)),
            EC.visibility_of_element_located((By.XPATH, L.PROMPT_FILE_SHEET)),
            message=f"'View' never opened the details of '{filename}'",
        )
        return self

    def close_file_details(self):
        # Escape out of a select inside the sheet can already be closing it.
        try:
            self.wait_with_timeout(5).until(
                EC.invisibility_of_element_located((By.XPATH, L.PROMPT_FILE_SHEET))
            )
            return self
        except TimeoutException:
            pass
        self.click_until(
            (By.XPATH, L.SHEET_CLOSE_BUTTON),
            EC.invisibility_of_element_located((By.XPATH, L.PROMPT_FILE_SHEET)),
            message="The file details sheet never closed",
        )
        return self

    # ---- Publish ----
    def is_publish_tab_visible(self) -> bool:
        return bool(self.wait.until(
            EC.visibility_of_element_located((By.XPATH, L.PUBLISH_DATASET_BUTTON))
        ))

    def click_publish(self):
        return super().click_publish(self._dataset_name)

    # ---- Getters ----
    def get_description_value(self) -> str:
        return self.wait.until(EC.visibility_of_element_located((By.XPATH, L.DESCRIPTION))).text.strip()

    def get_selected_sectors(self) -> list[str]:
        return self.selected_chips("Sector")

    def get_selected_geography(self) -> str:
        return ", ".join(self.selected_chips("Geography"))

    def get_selected_task_type(self) -> list[str]:
        return self.selected_chips("Task Type")

    def get_selected_domain(self) -> list[str]:
        return self.selected_chips("Domain")

    def get_selected_target_languages(self) -> list[str]:
        return self.selected_chips("Target Languages")

    def get_selected_target_model_types(self) -> list[str]:
        return self.selected_chips("Target Model Types")

    def get_date_created_value(self) -> str:
        return self.find((By.XPATH, L.DATE_CREATED_INPUT)).get_attribute("value")

    def get_source_website_value(self) -> str:
        return self.find((By.XPATH, L.SOURCE_INPUT)).get_attribute("value").strip()

    def get_selected_license_text(self) -> str:
        return self.find((By.XPATH, L.LICENSE_SELECT)).text.strip()

    def get_uploaded_resource_names(self) -> list[str]:
        self.wait.until(EC.presence_of_element_located((By.XPATH, L.DATAFILES_INPUT)))
        return [el.text.strip() for el in self.driver.find_elements(By.XPATH, L.UPLOADED_FILE_NAMES)]

    # ---- Data file columns (the data dictionary) ----
    def open_file_columns(self, name: str, field_id: str):
        """Open the data file `name`'s details sheet and wait for column `field_id`'s description box."""
        self.click_until(
            (By.XPATH, L.VIEW_FILE_BUTTON.format(name=name)),
            EC.visibility_of_element_located((By.XPATH, L.COLUMN_DESCRIPTION.format(field_id=field_id))),
            message=f"'View' never opened the columns of '{name}'",
        )
        return self

    def describe_column(self, field_id: str, text: str):
        """Type a column description and leave the box; it saves on blur."""
        box = (By.XPATH, L.COLUMN_DESCRIPTION.format(field_id=field_id))
        self.clear_and_type(box, text)
        self.find(box).send_keys(Keys.TAB)
        return self

    def column_description(self, field_id: str) -> str:
        return self.find((By.XPATH, L.COLUMN_DESCRIPTION.format(field_id=field_id))).get_attribute("value")
