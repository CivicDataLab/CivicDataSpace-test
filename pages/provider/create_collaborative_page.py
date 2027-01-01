# pages/provider/create_collaborative_page.py

import os
import re
import sys
from contextlib import contextmanager

from selenium.common.exceptions import TimeoutException
from selenium.webdriver import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from pages.provider.editor_wizard_page import EditorWizardPage
from locators.provider.create_dataset_locators import CreateDatasetLocators as D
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

    def connect_item(self, heading: str, title: str, search: str | None = None):
        """Search for the published item called `title`, pick it, and wait until it shows under `heading`."""
        if self.has_resources_card():
            self.search_picker(L.RESOURCE_SEARCH, search or title)
            self.press_chip(heading)  # "All" lists only the three newest matches of each kind
        else:
            self.search_picker(L.OLD_SEARCH[heading], search or title)
        result = (By.XPATH, L.SEARCH_RESULT.format(title=title))
        self.wait_with_timeout(30).until(
            EC.element_to_be_clickable(result), message=f"The search never offered {title!r}")
        self.click_until(result, lambda d: self.is_connected(heading, title, timeout=1),
                         message=f"{title!r} never showed as connected under {heading}")
        self.wait_until_saved()  # the row shows before its save lands; a reload now would lose it
        return self

    def press_chip(self, name: str):
        """Narrow the search results to one kind ("Events"), or back to "All"."""
        self.click((By.XPATH, L.CHIP.format(name=name)))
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

    def fill_new_dataset(self, name: str, description: str, sector: str, license_text: str, path_to_file: str,
                         tag: str = "Finance"):
        """The Resources card also publishes the dataset, so its form asks for a tag as well."""
        super().fill_new_dataset(name, description, sector, license_text, path_to_file)
        if self.has_resources_card():
            self.pick_in_drawer("Tags", tag)
        return self

    def fill_new_usecase(self, title: str, content: str, sector: str, sdg: str, dataset: str, path_to_image: str):
        """Fill the open Create Use Case drawer of the Resources card."""
        self.attach_in_drawer(path_to_image)
        self.clear_and_type(L.DRAWER_USECASE_TITLE, title)
        self.type_into_rich_editor(L.DRAWER_EDITOR, content)
        self.pick_in_drawer("Sectors", sector).pick_in_drawer("SDG Goals", sdg)
        self.search_picker("Search published datasets...", dataset)
        self.click_until((By.XPATH, L.DRAWER_FOUND.format(title=dataset)), self.gone(L.DRAWER_FOUND_LIST),
                         message=f"The drawer's dataset search never took {dataset!r}")
        return self

    def attach_in_drawer(self, path_to_file: str):
        self.wait.until(EC.presence_of_element_located(L.DRAWER_FILE)).send_keys(os.path.abspath(path_to_file))
        return self

    def pick_in_drawer(self, label: str, option: str):
        self.select_combobox_option((By.XPATH, W.FIELD_INPUT.format(label=label)), option)
        self.find(L.DRAWER_HEADING).click()  # the option list stays open after Escape; a click outside closes it
        return self

    def submit_drawer(self, label: str):
        self.js_click((By.XPATH, L.DRAWER_BUTTON.format(label=label)))
        return self

    def wait_for_no_drawer(self, timeout: int = 20):
        """On a timeout, say what the drawer shows: a refused field or the save's own error."""
        try:
            self.wait_with_timeout(timeout).until(self.gone(L.DRAWER))
        except TimeoutException:
            raise TimeoutException(f"The drawer was still open after {timeout}s: {self.drawer_text()[:600]!r}") from None
        return self

    def drawer_text(self) -> str:
        return " ".join(e.text for e in self.present_now(L.DRAWER))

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

    # ─── Resources card (DataSpaceFrontend#604) ─────────────────────────────────

    # choice in Add Resource -> title of the drawer it opens
    DRAWERS = {"Create Dataset": "Add Dataset", "Add Publication": "Add Publication", "Add Event": "Add Event",
               "Create Use Case": "Create Use Case"}

    def has_group(self, heading: str) -> bool:
        return bool(self.present_now((By.XPATH, L.GROUP.format(heading=heading))))

    def search_results(self, text: str) -> list[str]:
        """Titles of the listed results that contain `text`, sorted."""
        found = self.present_now((By.XPATH, L.RESULT_TITLES.format(text=text)))
        return sorted(e.text.strip() for e in found if e.is_displayed())

    def wait_for_results(self, text: str, want: list[str], timeout: int = 20) -> list[str]:
        """The results containing `text` once they are `want`, or as they stand at `timeout`."""
        try:
            self.wait_with_timeout(timeout).until(lambda d: self.search_results(text) == sorted(want))
        except TimeoutException:
            pass
        return self.search_results(text)

    def edit_controls(self) -> list[str]:
        """What the card offers for changing it; empty on a published collaborative."""
        controls = {"Add Resource": L.ADD_RESOURCE, "search": L.RESOURCE_SEARCH_INPUT, "Remove": L.REMOVE_ANY}
        return [name for name, locator in controls.items() if self.present_now(locator)]

    def wait_for_drawer(self, title: str):
        self.wait_with_timeout(20).until(
            EC.visibility_of_element_located((By.XPATH, L.DRAWER_TITLED.format(title=title))),
            message=f"The {title!r} drawer never opened")
        return self

    def open_new(self, choice: str):
        """Open the form behind a choice of Add Resource, e.g. "Add Event"."""
        return self.choose_resource(choice).wait_for_drawer(self.DRAWERS[choice])

    def open_editor(self, choice: str):
        """Choose `choice` of Add Resource and wait for its editor's drawer. A dataset asks its type first."""
        self.choose_resource(choice)
        if choice == "Create Dataset":
            self.click_until((By.XPATH, D.DATA_DATASET_CARD), EC.element_to_be_clickable((By.XPATH, D.CREATE_DATASET_BUTTON)),
                             message="The dataset type was never chosen")
            self.js_click((By.XPATH, D.CREATE_DATASET_BUTTON))
        return self.wait_for_drawer(self.DRAWERS[choice])

    def frame_path(self) -> str:
        """The address of the editor in the drawer; call inside in_editor()."""
        return self.driver.execute_script("return location.pathname")

    # Every choice of Add Resource is the item's own editor, in a frame (DataSpaceFrontend#615, #617)
    @contextmanager
    def in_editor(self, title: str = "Add Event"):
        """Work inside the drawer's editor; the block is left back on the card's page."""
        self.wait_with_timeout(60).until(
            EC.frame_to_be_available_and_switch_to_it((By.CSS_SELECTOR, f"iframe[title='{title}']")),
            message=f"The {title!r} drawer never showed its editor")
        try:
            yield self
        finally:
            self.driver.switch_to.default_content()

    def fill_new_publication(self, title: str, description: str, sector: str, geography: str, path_to_file: str):
        """Date, license and the signed-in user as contributor are already filled in."""
        self.attach_in_drawer(path_to_file)
        self.clear_and_type(L.DRAWER_PUBLICATION_TITLE, title)
        self.clear_and_type(L.DRAWER_PUBLICATION_DESCRIPTION, description)
        kind = (By.XPATH, W.SELECT_BY_LABEL.format(label="Publication Type"))
        self.choose_select_option(kind, self.get_select_options(kind)[0])
        return self.pick_in_drawer("Sector", sector).pick_in_drawer("Geography", geography)

    def drawer_shows(self, messages: list[str], timeout: int = 10) -> list[str]:
        """Which of `messages` the drawer does not show within `timeout`."""
        missing = lambda: [m for m in messages if m not in self.drawer_text()]
        try:
            self.wait_with_timeout(timeout).until(lambda d: not missing())
        except TimeoutException:
            pass
        return missing()

    # Keyboard only
    def _press(self, key):
        ActionChains(self.driver).send_keys(key).perform()
        return self

    def press_enter(self):
        return self._press(Keys.ENTER)

    def press_escape(self):
        return self._press(Keys.ESCAPE)

    def focused_text(self) -> str:
        """The first line of the focused control, without a leading plus sign."""
        text = self.driver.execute_script(
            "const e = document.activeElement; return e === document.body ? '' : (e.innerText || e.getAttribute('aria-label') || '');")
        return text.strip().split("\n")[0].removeprefix("+").strip()

    def tab_to(self, name: str, limit: int = 80):
        """Press Tab until the control called `name` has the focus."""
        for _ in range(limit):
            if self.focused_text() == name:
                return self
            self._press(Keys.TAB)
        raise AssertionError(f"{limit} presses of Tab never reached {name!r}; the focus is on {self.focused_text()!r}")

    # Phone width
    def use_phone_width(self, width: int, height: int = 844):
        """Emulated, because a Chrome window cannot be made this narrow everywhere."""
        self.driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride",
                                    {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": False})
        self.wait.until(lambda d: d.execute_script("return window.innerWidth") == width,
                        message=f"The page never became {width}px wide")
        return self

    def sideways_overflow(self, timeout: int = 5) -> list[str]:
        """What does not fit the screen's width, once a drawer has slid in; [] when all fits."""
        try:
            self.wait_with_timeout(timeout).until(lambda d: not self._sideways_overflow())
        except TimeoutException:
            pass
        return self._sideways_overflow()

    def _sideways_overflow(self) -> list[str]:
        """The page, a control in the open drawer (or in the card, when none is open), or a part of it that scrolls sideways."""
        drawers = self.present_now(L.DRAWER)
        return self.driver.execute_script("""
            const found = [], scope = arguments[0], page = document.documentElement;
            if (page.scrollWidth > innerWidth + 1) found.push(`page is ${page.scrollWidth}px wide`);
            for (const el of [scope, ...scope.querySelectorAll('*')]) {
              const box = el.getBoundingClientRect(), name = `${el.tagName.toLowerCase()} "${(el.innerText || '').slice(0, 30)}"`;
              if ((el === scope || el.matches('button, a, input:not([type=file]), textarea')) && box.width > 1 && box.right > innerWidth + 1)
                found.push(`${name} ends at ${Math.round(box.right)}px`);
              if ((el === scope || /auto|scroll/.test(getComputedStyle(el).overflowX)) && el.scrollWidth > el.clientWidth + 1)
                found.push(`${name} is ${el.scrollWidth}px wide inside ${el.clientWidth}px`);
            }
            return found.slice(0, 5);
        """, drawers[-1] if drawers else self.find(L.CARD_BOX))
