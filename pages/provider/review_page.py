# pages/provider/review_page.py
#
# The review controls on an item's publish step, and the Reviews page. Actions only; the tests assert.

from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC

from locators.provider.review_locators import ReviewLocators as L
from pages.base_page import BasePage


class ReviewPage(BasePage):
    def open_event_review(self, base_url: str, org_slug: str, event_id: str) -> "ReviewPage":
        self.driver.get(f"{base_url.rstrip('/')}/dashboard/organization/{org_slug}/events/edit/{event_id}/preview")
        return self

    def open_reviews(self, base_url: str, org_slug: str) -> "ReviewPage":
        self.driver.get(f"{base_url.rstrip('/')}/dashboard/organization/{org_slug}/reviews")
        return self

    def has_nav_link(self, section: str) -> bool:
        return bool(self.present_now((By.XPATH, L.NAV_LINK.format(section=section))))

    def follow_nav_link(self, section: str) -> "ReviewPage":
        """Move by the sidebar, which keeps what the app already loaded (a URL load does not)."""
        self.js_click((By.XPATH, L.NAV_LINK.format(section=section)))
        self.wait_with_timeout(30).until(lambda d: d.current_url.split("?")[0].rstrip("/").endswith(f"/{section}"),
                                         message=f"The sidebar never reached /{section}")
        return self

    def review_row(self, title: str) -> tuple[str, str]:
        """(the row's text, where its item link goes) on the Reviews page."""
        row = (By.XPATH, L.REVIEW_ROW.format(title=title))
        found = self.wait_with_timeout(30).until(EC.visibility_of_element_located(row), message=f"No review row for {title!r}")
        return found.text, found.find_element(By.TAG_NAME, "a").get_attribute("href")

    def button(self, label: str):
        return (By.XPATH, L.BUTTON.format(label=label))

    def wait_for_button(self, label: str, timeout: int = 45):
        return self.wait_with_timeout(timeout).until(
            EC.element_to_be_clickable(self.button(label)),
            message=f"No '{label}' button on {self.driver.current_url}")

    def has_button(self, label: str) -> bool:
        return bool(self.present_now(self.button(label)))

    def publish_buttons(self) -> list[str]:
        """Labels of every button that publishes or unpublishes. Ask only once the step has rendered."""
        return [b.get_attribute("textContent").strip() for b in self.present_now(L.PUBLISH_BUTTONS)]

    def wait_for_text(self, text: str, timeout: int = 30) -> str:
        return self.wait_with_timeout(timeout).until(
            EC.visibility_of_element_located((By.XPATH, L.TEXT.format(text=text))),
            message=f"{text!r} never showed on {self.driver.current_url}").text.strip()

    def toast_shown(self, text: str, timeout: int = 20) -> bool:
        try:
            self.wait_with_timeout(timeout).until(
                EC.visibility_of_element_located((By.XPATH, L.TOAST.format(text=text))))
            return True
        except TimeoutException:
            return False

    def press(self, label: str) -> "ReviewPage":
        """Click a control button once it is ready. Once only: a second Submit would be refused."""
        # The design-system button marks itself disabled with aria-disabled while the item loads.
        self.wait_with_timeout(45).until(
            lambda d: self.wait_for_button(label).get_attribute("aria-disabled") != "true",
            message=f"'{label}' stayed disabled on {self.driver.current_url}")
        self.js_click(self.button(label))
        return self

    def send_back(self, note: str) -> "ReviewPage":
        self.wait_for_button("Send back")
        self.click_until(self.button("Send back"), EC.visibility_of_element_located(L.SEND_BACK_NOTE),
                         message="'Send back' never opened its dialog")
        self.find(L.SEND_BACK_NOTE).send_keys(note)
        self.js_click(L.SEND_BACK_CONFIRM)
        return self

    def fill_note(self, note: str) -> "ReviewPage":
        """Type into the open note dialog (decline, request unpublish) and submit it."""
        self.find(L.DIALOG_NOTE).send_keys(note)
        self.js_click(L.DIALOG_SUBMIT)
        return self

    def press_with_note(self, label: str, note: str) -> "ReviewPage":
        self.wait_for_button(label)
        self.click_until(self.button(label), EC.visibility_of_element_located(L.DIALOG_NOTE),
                         message=f"'{label}' never opened its dialog")
        return self.fill_note(note)
