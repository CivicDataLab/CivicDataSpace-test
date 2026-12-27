# pages/provider/wizard_validation_page.py

from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from locators.provider.editor_wizard_locators import EditorWizardLocators as W
from pages.provider.editor_wizard_page import EditorWizardPage

# The box of the visible element whose own text starts with arguments[0], in viewport coordinates.
_BOX_JS = """
var text = arguments[0], found = null;
document.querySelectorAll('main *').forEach(function (e) {
  var own = Array.from(e.childNodes).filter(function (n) { return n.nodeType == 3; })
    .map(function (n) { return n.textContent; }).join('').trim();
  if (own.indexOf(text) === 0 && e.offsetParent !== null) { found = e; }
});
if (!found) return null;
var b = found.getBoundingClientRect();
return {top: b.top, bottom: b.bottom, viewport: window.innerHeight};
"""

# Messages of visible field errors (elements whose id ends in -error) that no
# aria-invalid control points to through aria-describedby.
_UNASSOCIATED_JS = """
var out = [];
document.querySelectorAll('main [id$="-error"]').forEach(function (err) {
  if (err.offsetParent === null || !err.textContent.trim()) return;
  var linked = false;
  document.querySelectorAll('[aria-describedby]').forEach(function (c) {
    if ((c.getAttribute('aria-describedby') || '').split(/\\s+/).indexOf(err.id) >= 0 &&
        c.getAttribute('aria-invalid') === 'true') linked = true;
  });
  if (!linked) out.push(err.textContent.trim());
});
return out;
"""


class WizardValidationPage(EditorWizardPage):
    """What a wizard step says when Continue is pressed with required fields missing."""

    def message_box(self, text: str):
        """Where the visible message starting with `text` sits, or None when it is not shown."""
        return self.driver.execute_script(_BOX_JS, text)

    def press_continue(self, first_message: str) -> "WizardValidationPage":
        """Press Continue once the step has missing fields and wait for `first_message` to show.

        Fails if the editor moves on instead, or if the message never appears.
        """
        before = self.driver.current_url
        try:
            self.click_until(
                W.CONTINUE_BUTTON, lambda d: self.message_box(first_message) is not None,
                attempts=1, wait_each=15,
                message=f"No {first_message!r} message after pressing Continue",
            )
        except TimeoutException as exc:
            moved = " (the editor moved on)" if self.driver.current_url != before else ""
            raise AssertionError(f"{exc.msg}{moved}") from None
        assert self.driver.current_url == before, "Continue moved on although required fields are missing"
        return self

    def wait_for_field(self, label: str, timeout: int = 30) -> "WizardValidationPage":
        """Wait until the field labelled `label` has rendered (the step's form replaced its loading skeleton)."""
        loc = (By.XPATH, f"//label[contains(normalize-space(),'{label}')]/following::*[@role='combobox'][1]")
        self.wait_with_timeout(timeout).until(
            EC.visibility_of_element_located(loc), message=f"The {label!r} field never rendered")
        return self

    def has_message(self, text: str) -> bool:
        return self.message_box(text) is not None

    def missing_messages(self, texts, timeout: int = 5) -> list[str]:
        """Which of `texts` are still not shown after `timeout`s (field errors can render one after another)."""
        missing = list(texts)

        def all_shown(d):
            missing[:] = [t for t in texts if not self.has_message(t)]
            return not missing

        try:
            self.wait_with_timeout(timeout).until(all_shown)
        except TimeoutException:
            pass
        return missing

    def is_in_view(self, text: str) -> bool:
        """Is the message `text` fully inside the visible part of the window?"""
        box = self.message_box(text)
        return bool(box) and box["top"] >= 0 and box["bottom"] <= box["viewport"]

    def any_in_view(self, texts, timeout: int = 5) -> bool:
        """Does one of `texts` come to rest inside the window? The page smooth-scrolls to the first error."""
        try:
            WebDriverWait(self.driver, timeout, poll_frequency=0.2).until(lambda d: any(self.is_in_view(t) for t in texts))
            return True
        except TimeoutException:
            return False

    def unassociated_errors(self, timeout: int = 10) -> list[str]:
        """Visible field errors that no invalid control is linked to after `timeout`s.

        Under load the rich-text editor is marked invalid a moment after its
        error shows; an error that is really unlinked stays unlinked.
        """
        orphans = []

        def all_linked(d):
            orphans[:] = d.execute_script(_UNASSOCIATED_JS)
            return not orphans

        try:
            self.wait_with_timeout(timeout).until(all_linked)
        except TimeoutException:
            pass
        return orphans

    def first_error_focus(self, timeout: int = 5) -> dict:
        """The first visible field error, and whether keyboard focus came to rest on its control (or inside it).

        The control is the one whose aria-describedby names the error, else the element
        whose id is the error's id without '-error'. 'active' describes what holds focus.
        """
        js = """
        var err = Array.from(document.querySelectorAll('main [id$="-error"]')).find(function (e) {
          return e.offsetParent !== null && e.textContent.trim(); });
        if (!err) return null;
        var field = Array.from(document.querySelectorAll('[aria-describedby]')).find(function (c) {
          return (c.getAttribute('aria-describedby') || '').split(/\\s+/).indexOf(err.id) >= 0; })
          || document.getElementById(err.id.replace(/-error$/, ''));
        var a = document.activeElement;
        return {error: err.textContent.trim(), focused: !!field && !!a && (field === a || field.contains(a)),
                active: a ? a.tagName + (a.id ? '#' + a.id : '') + ' ' + (a.getAttribute('aria-label') || '') : null};
        """
        state = {}

        def focused(d):
            state.update(d.execute_script(js) or {})
            return state.get("focused")

        try:
            WebDriverWait(self.driver, timeout, poll_frequency=0.2).until(focused)
        except TimeoutException:
            pass
        return state

    def press_continue_with_keyboard(self, first_message: str, attempts: int = 3) -> "WizardValidationPage":
        """Keyboard user's Continue: focus the button, press Enter, wait for `first_message`.

        A mouse click from Selenium lands while the headless window is not focused, and
        Chrome then hands focus back to <body>, which hides where the page moved focus.
        Enter is retried because a press before hydration does nothing.
        """
        import time

        from selenium.webdriver.common.keys import Keys

        # ponytail: fixed settle. Pressed straight after the step renders, the errors show
        # but focus stays on Continue (the page's focus timer runs before they render);
        # replace with a readiness signal if the step ever exposes one.
        time.sleep(2)
        for _ in range(attempts):
            button = self.wait.until(EC.element_to_be_clickable(W.CONTINUE_BUTTON))
            self.driver.execute_script("arguments[0].focus()", button)
            button.send_keys(Keys.ENTER)
            try:
                WebDriverWait(self.driver, 10).until(lambda d: self.message_box(first_message) is not None)
                return self
            except TimeoutException:
                pass
        raise AssertionError(f"No {first_message!r} message after pressing Enter on Continue {attempts} times")
