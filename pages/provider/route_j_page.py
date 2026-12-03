# pages/provider/route_j_page.py
#
# Opens a signed-in dashboard route by URL and reports what it settled on:
# the final path, the page text, field values. Actions only; tests assert.

import os
import re

from selenium.common.exceptions import StaleElementReferenceException, TimeoutException
from selenium.webdriver.common.by import By

from pages.home_page import HomePage
from pages.provider.editor_wizard_page import EditorWizardPage

ERROR_MARKERS = ("This page could not be found", "Application error", "Something went wrong", "404")
DASHBOARD_BASE = re.compile(r"(https?://[^/]+(?:/[a-z]{2})?/dashboard/[^/]+/[^/]+)")


class RouteJPage(EditorWizardPage):

    def individual_base(self, logged_in_provider) -> str:
        """The signed-in user's own dashboard URL, up to the entity type and slug."""
        logged_in_provider.goto_my_dashboard()
        self.wait_with_timeout(30).until(lambda d: DASHBOARD_BASE.search(d.current_url), message="No dashboard URL")
        return DASHBOARD_BASE.search(self.driver.current_url).group(1)

    def path(self) -> str:
        return self.driver.current_url.split("?")[0]

    def main_text(self) -> str:
        try:
            mains = self.driver.find_elements(By.TAG_NAME, "main")
            return (mains[0] if mains else self.driver.find_element(By.TAG_NAME, "body")).text
        except StaleElementReferenceException:
            return self.main_text()

    def input_value(self, name: str) -> str:
        found = self.driver.find_elements(By.CSS_SELECTOR, f"main [name='{name}']")
        return (found[0].get_attribute("value") or "") if found else ""

    def open(self, url: str, ends_with: str, needles=(), values=None, timeout: int = 45) -> str:
        """Load `url` and wait until it has landed on a path ending `ends_with`, shows every
        text in `needles` and holds every `values` {input name: value}; return the page text.

        Fails naming the route, where it ended up and what is missing.
        """
        values = values or {}
        self.driver.get(url)

        def state(d):
            text = self.main_text()
            missing = [n for n in needles if n not in text]
            wrong = {k: self.input_value(k) for k, v in values.items() if self.input_value(k) != v}
            return self.path().endswith(ends_with) and not missing and not wrong

        try:
            self.wait_with_timeout(timeout).until(state)
        except TimeoutException:
            text = self.main_text()
            pending = [n for n in needles if n not in text]
            wrong = {k: (self.input_value(k), v) for k, v in values.items() if self.input_value(k) != v}
            errors = [m for m in ERROR_MARKERS if m in text]
            raise AssertionError(
                f"{url}: wanted a page at ...{ends_with} showing {pending or 'its content'}"
                f"{' with fields (found, expected) ' + str(wrong) if wrong else ''}; "
                f"it is at {self.driver.current_url}{' and shows an error ' + str(errors) if errors else ''}; "
                f"text: {' | '.join(text.split(chr(10)))[:400]}")
        return self.main_text()

    def iframe_src(self) -> str:
        found = self.driver.find_elements(By.CSS_SELECTOR, "main iframe")
        return (found[0].get_attribute("src") or "") if found else ""

    def wait_for_text(self, text: str, timeout: int = 20) -> bool:
        try:
            self.wait_with_timeout(timeout).until(lambda d: text in self.main_text())
            return True
        except TimeoutException:
            return False


def sign_in_as(driver, base_url: str, account: int):
    """Replace the browser's session with account `account`'s (the previous one is logged out)."""
    email, password = os.getenv(f"TEST_EMAIL_{account}"), os.getenv(f"TEST_PASSWORD_{account}")
    assert email and password, f"TEST_EMAIL_{account} / TEST_PASSWORD_{account} are not set"
    home = HomePage(driver, base_url)
    home.go_to_login(flow="provider", email=email, password=password, reuse_session=False)
    return RouteJPage(driver)
