# pages/provider/editor_wizard_page.py

import os
import re

from selenium.webdriver import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    ElementNotInteractableException, StaleElementReferenceException, TimeoutException,
)
from selenium.webdriver.support.ui import WebDriverWait
from pages.base_page import BasePage
from locators.provider.editor_wizard_locators import EditorWizardLocators as W


class EditorWizardPage(BasePage):
    """Steps, fields and publishing shared by the entity editor wizards (see W)."""

    ENTITY = ""  # "Use Case", "Collaborative", ... as in "Publish <ENTITY>"

    # ─── Classification fields ──────────────────────────────────────────────────

    def select_field_options(self, label: str, values: list[str], chips: bool = True):
        """Pick each value; with `chips`, confirm it shows as a chip (single-selects show none)."""
        field = (By.XPATH, W.FIELD_INPUT.format(label=label))
        chip_locator = (By.XPATH, W.FIELD_CHIPS.format(label=label))

        def titles():
            return [el.get_attribute("title") for el in self.present_now(chip_locator)]

        for val in values:
            if not chips:
                self.select_combobox_option(field, val)
                continue
            before = titles()
            if val in before:
                continue

            def picked(d):
                now = titles()
                return val in now or len(now) > len(before)

            # The editor re-renders a field when the previous field's save
            # refetches: the option click is swallowed or the input goes stale
            # mid-pick. That used to surface later as a blank timeout on the chips.
            last = None
            for attempt in range(3):
                try:
                    if attempt:  # let the last pick's save land, or a re-pick saves stale form state
                        self.wait_until_synced()
                    if not picked(None):  # a slow chip from the last attempt: do not toggle it off
                        self.select_combobox_option(field, val)
                    self.wait_with_timeout(5).until(picked)
                    # The pick registers, then the save's refetch can reset the form and drop
                    # the chip (prv_003 read an empty SDG Goals right after picking). Settle, then check.
                    self.wait_until_synced()
                    if not picked(None):
                        raise TimeoutException(f"{label!r}: {val!r} was dropped when the pick saved")
                    break
                except (TimeoutException, StaleElementReferenceException) as exc:
                    last = exc
            else:
                raise TimeoutException(
                    f"{label!r}: picking {val!r} never registered. Selected: {titles()}. Last error: {last}"
                )
        return self

    def selected_chips(self, label: str) -> list[str]:
        self.wait.until(EC.presence_of_element_located((By.XPATH, W.FIELD_INPUT.format(label=label))))
        return [el.get_attribute("title")
                for el in self.driver.find_elements(By.XPATH, W.FIELD_CHIPS.format(label=label))]

    def select_sectors(self, items: list[str]):
        return self.select_field_options("Sectors", items)

    def select_sdg_goals(self, value: str):
        return self.select_field_options("SDG Goals", [value])

    def select_tags(self, items: list[str]):
        return self.select_field_options("Tags", items)

    def select_geography(self, name: str):
        """Pick the geography called `name`, whatever parent its option shows."""
        self.wait_until_saved()
        combo = self.wait.until(
            EC.element_to_be_clickable((By.XPATH, W.FIELD_INPUT.format(label="Geography")))
        )
        self.driver.execute_script("arguments[0].scrollIntoView({block:'center'});", combo)
        combo.click()
        combo.send_keys(name)
        option = (By.XPATH, W.GEOGRAPHY_OPTION.format(listbox=combo.get_attribute("aria-controls"), name=name))
        self.wait_with_timeout(30).until(
            EC.element_to_be_clickable(option), message=f"No geography option for {name!r}"
        ).click()
        ActionChains(self.driver).send_keys(Keys.ESCAPE).perform()  # the combo re-renders on select
        self.wait_for_autosave(trigger_blur=False)
        return self

    def get_selected_sectors(self) -> list[str]:
        return self.selected_chips("Sectors")

    def get_selected_sdg_goals(self) -> list[str]:
        return self.selected_chips("SDG Goals")

    def get_selected_tags(self) -> list[str]:
        return self.selected_chips("Tags")

    def get_selected_geography(self) -> list[str]:
        return self.selected_chips("Geography")

    # ─── Button-style selects (Radix: they open on a real pointer press) ───────

    def _open_select(self, trigger_locator):
        self.wait_until_saved()
        trigger = self.wait.until(EC.element_to_be_clickable(trigger_locator))
        self.driver.execute_script("arguments[0].scrollIntoView({block:'center'});", trigger)
        trigger.click()
        listbox = self.wait.until(lambda d: trigger.get_attribute("aria-controls") or False)
        return trigger, listbox

    def choose_select_option(self, trigger_locator, text: str):
        trigger, listbox = self._open_select(trigger_locator)
        self.wait_with_timeout(15).until(
            EC.element_to_be_clickable((By.XPATH, W.SELECT_OPTION.format(listbox=listbox, text=text))),
            message=f"No {text!r} option in the select",
        ).click()
        self.wait_with_timeout(10).until(
            lambda d: text in trigger.text, message=f"The select never showed {text!r}"
        )
        return self

    def get_select_options(self, trigger_locator) -> list[str]:
        _, listbox = self._open_select(trigger_locator)
        options = self.wait_with_timeout(30).until(
            lambda d: d.find_elements(By.XPATH, W.LISTBOX_OPTIONS.format(listbox=listbox)) or False,
            message="The select listed no options",
        )
        values = [o.get_attribute("textContent").strip() for o in options]
        ActionChains(self.driver).send_keys(Keys.ESCAPE).perform()
        return values

    # ─── Images ─────────────────────────────────────────────────────────────────

    def upload_image(self, label: str, path_to_file: str):
        """Upload into the `label` image field and wait for its preview."""
        self.wait_until_saved()
        field = self.wait.until(
            EC.presence_of_element_located((By.XPATH, W.IMAGE_FILE_INPUT.format(label=label)))
        )
        field.send_keys(os.path.abspath(path_to_file))
        self.wait_with_timeout(30).until(
            EC.visibility_of_element_located((By.XPATH, W.IMAGE_PREVIEW.format(label=label))),
            message=f"No '{label}' preview after uploading {os.path.basename(path_to_file)}",
        )
        self.wait_until_saved()
        return self

    # ─── Connecting published items ─────────────────────────────────────────────

    def connect_first(self, placeholder: str, heading: str) -> str:
        """Open the picker, connect its first result, return that result's title."""
        search = self.wait.until(
            EC.element_to_be_clickable((By.XPATH, W.PICKER_SEARCH.format(placeholder=placeholder)))
        )
        self.driver.execute_script("arguments[0].scrollIntoView({block:'center'});", search)
        search.click()
        first = self.wait_with_timeout(30).until(
            EC.element_to_be_clickable(W.PICKER_RESULT),
            message=f"The {heading} picker listed no published items",
        )
        title = first.text.split("\n")[0].strip()
        first.click()
        self.wait_with_timeout(20).until(
            EC.visibility_of_element_located(
                (By.XPATH, W.CONNECTED_TITLE.format(heading=heading, title=title))
            ),
            message=f"'{title}' never showed as connected under {heading}",
        )
        self.wait_until_saved()  # the card shows before the autosave lands; a reload now would lose it
        return title

    def connect_first_dataset(self) -> str:
        return self.connect_first("Search published datasets...", "Datasets")

    def remove_chip(self, label: str, value: str):
        self.wait_until_saved()
        btn = self.find((By.XPATH, W.CHIP_REMOVE.format(label=label, value=value)))
        self.driver.execute_script("arguments[0].scrollIntoView({block:'center'});", btn)
        btn.click()
        self.wait_with_timeout(10).until(
            lambda d: value not in self.selected_chips(label), message=f"'{value}' chip never went away"
        )
        self.wait_for_autosave(trigger_blur=False)
        return self

    def search_picker(self, placeholder: str, text: str):
        search = self.wait.until(
            EC.element_to_be_clickable((By.XPATH, W.PICKER_SEARCH.format(placeholder=placeholder)))
        )
        self.driver.execute_script("arguments[0].scrollIntoView({block:'center'});", search)
        search.click()
        search.send_keys(text)
        return self

    def wait_for_picker_result(self, text: str, timeout: int = 20) -> list[str]:
        """The picker's offered rows once one of them shows `text`."""
        rows = lambda: [e.text.strip() for e in self.finds(W.PICKER_RESULT)]
        self.wait_with_timeout(timeout).until(
            lambda d: any(text in r for r in rows()), message=f"The picker never offered {text!r}; offered {rows()}"
        )
        return rows()

    def get_picker_empty_text(self) -> str:
        return self.wait_with_timeout(30).until(
            EC.visibility_of_element_located(W.PICKER_EMPTY), message="The picker never showed an empty state"
        ).text.strip()

    def remove_connected(self, title: str):
        self.wait_until_saved()
        btn = self.wait.until(EC.element_to_be_clickable((By.XPATH, W.REMOVE_CONNECTED.format(title=title))))
        self.driver.execute_script("arguments[0].scrollIntoView({block:'center'});", btn)
        btn.click()
        self.wait_with_timeout(20).until(
            EC.invisibility_of_element_located((By.XPATH, W.REMOVE_CONNECTED.format(title=title))),
            message=f"'{title}' stayed connected",
        )
        self.wait_until_saved()
        return self

    def is_connected(self, heading: str, title: str, timeout: int = 10) -> bool:
        """Whether `title` shows under `heading`; connected cards load after the form."""
        try:
            self.wait_with_timeout(timeout).until(EC.presence_of_element_located(
                (By.XPATH, W.CONNECTED_TITLE.format(heading=heading, title=title))))
            return True
        except TimeoutException:
            return False

    # ─── Validation state ───────────────────────────────────────────────────────

    def get_inline_errors(self) -> list[str]:
        return list(dict.fromkeys(e.text.strip() for e in self.finds(W.INLINE_ERRORS) if e.text.strip()))

    def get_step_text(self, label: str) -> str:
        """The stepper button's text, e.g. 'Metadata Name, ... Incomplete'."""
        return " ".join(self.find((By.XPATH, W.STEP.format(label=label))).text.split())

    def wait_for_step_text(self, label: str, text: str, timeout: int = 15) -> str:
        """The stepper button's text once it contains `text`, or as it stands after `timeout`s.

        The review page renders every step as 'Completed' until the draft has loaded.
        """
        try:
            self.wait_with_timeout(timeout).until(lambda d: text in self.get_step_text(label))
        except TimeoutException:
            pass
        return self.get_step_text(label)

    def wait_until_step_completed(self, label: str, timeout: int = 20):
        """Wait for the stepper to mark `label` Completed.

        The use case Connect step counts its datasets from the server copy, which
        only updates when a refetch after the connect lands, about 1.5s after the
        card shows. Until then Continue does nothing. If the refetch never lands
        (a slow dev API), Continue stays dead; this names that instead of a 60s
        click timeout.
        """
        self.wait_with_timeout(timeout).until(
            lambda d: "Completed" in self.get_step_text(label),
            message=f"The {label} step never showed Completed, so Continue would do nothing "
                    f"(its data refetch never landed): {self.get_step_text(label)!r}",
        )
        return self

    def get_page_text(self) -> str:
        return self.find((By.TAG_NAME, "main")).text

    def page_text_once_shown(self, messages, timeout: int = 15) -> str:
        """The step's text once every one of `messages` shows, or as it stands at `timeout`.

        Validation and review lists render a moment after a click or a load.
        """
        try:
            self.wait_with_timeout(timeout).until(lambda d: all(m in self.get_page_text() for m in messages))
        except TimeoutException:
            pass
        return self.get_page_text()

    def press_step(self, label: str):
        """Click a stepper button without expecting it to open."""
        self.wait_until_saved()
        btn = self.wait.until(EC.element_to_be_clickable((By.XPATH, W.STEP.format(label=label))))
        self.driver.execute_script("arguments[0].scrollIntoView({block:'center'});", btn)
        btn.click()
        return self

    def click_previous(self, to_step: str):
        self.wait_until_saved()
        self.click_until(
            W.PREVIOUS_BUTTON,
            lambda d: f"/{to_step}" in d.current_url,
            message=f"Previous never reached the '{to_step}' step",
        )
        return self

    def open_step_url(self, segment: str):
        """Open this record's `segment` step by URL (reload), once the last edit has saved."""
        self.wait_until_synced(confirm=False)  # navigating mid-save drops the edit
        base = self.driver.current_url.rsplit("/", 1)[0]
        self.driver.get(f"{base}/{segment}")
        self.wait.until(EC.presence_of_element_located((By.XPATH, W.STEP.format(label=""))))
        self.wait_until_saved()
        return self

    def is_publish_enabled(self) -> bool:
        btn = self.wait.until(
            EC.presence_of_element_located((By.XPATH, W.PUBLISH_BUTTON.format(entity=self.ENTITY)))
        )
        return btn.get_attribute("aria-disabled") != "true" and btn.is_enabled()

    # ─── Navigation and publishing ──────────────────────────────────────────────

    def click_continue(self, to_step: str):
        """Continue to the next step; `to_step` is its URL segment."""
        self.wait_until_saved()
        self.click_until(
            W.CONTINUE_BUTTON,
            lambda d: f"/{to_step}" in d.current_url,
            message=f"Continue never reached the '{to_step}' step",
        )
        return self

    def press_continue(self):
        """Click Continue once, for steps expected to block it."""
        self.wait_until_saved()
        btn = self.wait.until(EC.presence_of_element_located(W.CONTINUE_BUTTON))
        self.driver.execute_script("arguments[0].scrollIntoView({block:'center'});arguments[0].click();", btn)
        return self

    def press_publish(self):
        """Click Publish once, for drafts expected to be blocked."""
        self.wait_until_saved()
        btn = self.wait.until(EC.presence_of_element_located((By.XPATH, W.PUBLISH_BUTTON.format(entity=self.ENTITY))))
        self.driver.execute_script("arguments[0].scrollIntoView({block:'center'});arguments[0].click();", btn)
        return self

    def is_text_shown(self, text: str, timeout: int = 10) -> bool:
        return self.is_visible((By.XPATH, W.TEXT.format(text=text)), timeout=timeout)

    def page_text(self, timeout: int = 30) -> str:
        """The step's visible text once it has rendered past the step list."""
        return self.wait_with_timeout(timeout).until(
            lambda d: (t := d.find_element(*W.MAIN).text) and "Previous" in t and t
        )

    STEP_URL = re.compile(r"/(resources|metadata|publish|builder|connect|about|people|content|versions|details)$")

    def wait_for_editor(self):
        """Wait until an editor has settled on one of its steps.

        Opening a draft first lands on the bare `/edit` URL and is then redirected
        to the step it was left at, so the URL alone cannot be read before that.
        """
        self.wait_with_timeout(30).until(
            lambda d: self.STEP_URL.search(d.current_url), message="The editor never settled on a step"
        )
        return self

    def type_without_leaving(self, text: str):
        """Type into the step's DRAFT_FIELD and stay in it, so its save has not started."""
        field = self.wait.until(EC.element_to_be_clickable(self.DRAFT_FIELD))
        field.click()
        field.send_keys(text)
        return self

    def save_status(self) -> str:
        """The header's save badge text."""
        return self.wait.until(EC.visibility_of_element_located(W.SAVE_STATUS)).text.strip()

    def header_title(self) -> str:
        return self.find(W.HEADER_TITLE).get_attribute("title").strip()

    def rename_in_header(self, field_name: str, title: str):
        """Edit the header's title through its pencil, then leave the field (blur saves it)."""
        field = (By.XPATH, W.HEADER_TITLE_INPUT.format(name=field_name))
        self.click_until(W.EDIT_TITLE, EC.visibility_of_element_located(field), message="Edit title never opened the title field")
        import platform
        box = self.find(field)
        box.send_keys(Keys.COMMAND if platform.system() == "Darwin" else Keys.CONTROL, "a")
        box.send_keys(title, Keys.TAB)
        return self

    def wait_until_synced(self, timeout: int = 30, confirm: bool = True):
        """Wait for a started autosave to finish and the header to read 'All changes saved'.

        The header says 'Saving…' with a single ellipsis character, which the
        three-dot text `wait_until_saved` looks for never matches, so that helper
        returns at once. A save begins as soon as a field changes, so the
        indicator gets a short window to appear before waiting for it to clear.
        With `confirm=False` it stops there: some views (a file's details panel)
        never show 'All changes saved'.
        """
        # Since DataSpaceFrontend#544 a field saves when it loses focus, and the header
        # reads 'Unsaved changes' until then. Leave the field, as a user moving on would.
        unsaved = self.driver.execute_script(
            "return [...document.querySelectorAll('body *')].find(e => !e.children.length"
            " && e.textContent.trim() === 'Unsaved changes') || null;"
        )
        if unsaved:
            try:
                ActionChains(self.driver).move_to_element(unsaved).click().perform()
            except (ElementNotInteractableException, StaleElementReferenceException):
                pass  # the header changed before the click: the save has already started
        saving = (By.XPATH, "//*[normalize-space(text())='Saving…']")
        saved = (By.XPATH, "//*[normalize-space(text())='All changes saved']")
        # The header flips to 'Unsaved changes' on any edit, so 'All changes saved'
        # with nothing left to blur means there is no save to wait for.
        if unsaved or not self.present_now(saved):
            try:
                WebDriverWait(self.driver, 3, poll_frequency=0.05).until(EC.presence_of_element_located(saving))
            except TimeoutException:
                pass  # already finished, or nothing changed
        self.wait_with_timeout(timeout).until(
            self.gone(saving), message="The editor is still saving"
        )
        self.wait_with_timeout(timeout).until(self.saves_settled, message="A save request is still in flight")
        if confirm:
            self.wait_with_timeout(timeout).until(
                EC.visibility_of_element_located((By.XPATH, "//*[normalize-space(text())='All changes saved']")),
                message="The editor never reported 'All changes saved'",
            )
        return self

    def open_step(self, segment: str):
        """Open another step of the same record by URL (the last path segment) and wait for the save to settle.

        Loading the URL is also how a test reads back what was saved: the page
        is rebuilt from the backend, not from the form's state.
        """
        self.wait_until_synced()
        url = self.driver.current_url.split("?")[0].rsplit("/", 1)[0]
        self.driver.get(f"{url}/{segment}")
        self.wait_with_timeout(30).until(lambda d: f"/{segment}" in d.current_url)
        return self.wait_until_synced()

    def reload(self):
        """Reload the current step from the backend, once every edit has been saved."""
        self.wait_until_synced()
        self.driver.refresh()
        return self.wait_until_synced()

    def review_reports_no_file(self) -> bool:
        """The review step says no file was added (its summary of the draft came back empty)."""
        self.wait_until_saved()
        return bool(self.present_now((By.XPATH, W.REVIEW_NO_FILE)))

    def click_publish(self, name: str):
        self.wait_until_saved()
        self.click_until(
            (By.XPATH, W.PUBLISH_BUTTON.format(entity=self.ENTITY)),
            lambda d: "/edit/" not in d.current_url,
            message=f"Publish {self.ENTITY} never left the editor",
        )
        self._published_name = name
        return self

    def is_published(self) -> bool:
        """After publishing, the list shows this item's row as Published."""
        try:
            self.wait_with_timeout(30).until(
                EC.visibility_of_element_located(
                    (By.XPATH, W.PUBLISHED_ROW.format(name=self._published_name))
                )
            )
            return True
        except TimeoutException:
            return False

    # ─── People & Organisations (EntityRowPicker with a relationship per row) ───

    def add_person_or_org(self, query: str, title: str):
        """Search the People & Organisations picker for `query` and add the row titled `title`."""
        self.search_picker(W.PEOPLE_SEARCH, query)
        self.wait_for_picker_result(title)
        self.click_until(
            (By.XPATH, W.PICKER_ROW.format(title=title)),
            EC.visibility_of_element_located((By.XPATH, W.RELATIONSHIP_SELECT.format(title=title))),
            message=f"{title!r} never showed (saved) under {W.PEOPLE_HEADING}",
        )
        return self

    def set_relationship(self, title: str, role: str):
        """Pick `role` (Partner / Supporter) in the connected organisation's relationship select."""
        row_select = (By.XPATH, W.RELATIONSHIP_SELECT.format(title=title))
        _, listbox = self._open_select(row_select)
        self.wait_with_timeout(15).until(
            EC.element_to_be_clickable((By.XPATH, W.SELECT_OPTION.format(listbox=listbox, text=role))),
            message=f"No {role!r} relationship offered for {title!r}",
        ).click()
        # The row is re-rendered (a spinner while it is unlinked and linked again), so find it afresh.
        self.wait_with_timeout(20).until(
            lambda d: [e.text.strip() for e in self.present_now(row_select)] == [role],
            message=f"{title!r} never read {role!r}",
        )
        return self

    def relationship(self, title: str) -> str:
        return self.wait.until(EC.visibility_of_element_located(
            (By.XPATH, W.RELATIONSHIP_SELECT.format(title=title)))).text.strip()

    # ─── "+ Create New Dataset" sheet ───────────────────────────────────────────

    def open_new_dataset_sheet(self):
        self.click_until(W.NEW_DATASET_BUTTON, EC.visibility_of_element_located(W.NEW_DATASET_SAVE),
                         message="'+ Create New Dataset' never opened the Add Dataset sheet")
        return self

    def fill_new_dataset(self, name: str, description: str, sector: str, license_text: str, path_to_file: str):
        self.find(W.NEW_DATASET_NAME).send_keys(name)
        self.find(W.NEW_DATASET_DESCRIPTION).send_keys(description)
        self.select_combobox_option((By.XPATH, W.FIELD_INPUT.format(label="Sector")), sector)
        self.find(W.NEW_DATASET_DETAILS).click()  # the option list stays open after Escape; a click outside closes it
        self.js_click((By.XPATH, W.NEW_DATASET_ACCESS.format(text="Open Access")))
        self.choose_select_option((By.XPATH, W.SELECT_BY_LABEL.format(label="License")), license_text)
        self.find(W.NEW_DATASET_FILE).send_keys(os.path.abspath(path_to_file))
        return self

    def save_new_dataset(self):
        self.js_click(W.NEW_DATASET_SAVE)
        return self

    def new_dataset_sheet_text(self) -> str:
        return self.find(W.NEW_DATASET_SHEET).text

    def wait_new_dataset_sheet_closed(self, timeout: int = 60):
        self.wait_with_timeout(timeout).until(EC.invisibility_of_element_located(W.NEW_DATASET_SAVE),
                                              message="The Add Dataset sheet stayed open after saving")
        return self

    def toast_text(self, containing: str, timeout: int = 15) -> str:
        """The text of the toast that contains `containing`, or "" when none shows."""
        try:
            return self.wait_with_timeout(timeout).until(EC.visibility_of_any_elements_located(
                (By.XPATH, W.TOAST_CONTAINING.format(text=containing))))[0].text
        except TimeoutException:
            return ""
