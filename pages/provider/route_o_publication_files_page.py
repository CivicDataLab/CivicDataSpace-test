# pages/provider/route_o_publication_files_page.py

from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.by import By

from locators.provider.route_o_locators import RouteOLocators as L
from pages.base_page import BasePage


class PublicationFilesPage(BasePage):
    """The publication editor's Files list: order and remove (actions only)."""

    def titles(self) -> list[str]:
        return [e.text.strip() for e in self.driver.find_elements(*L.BLOCK_TITLES)]

    def wait_for_titles(self, expected: list[str]) -> list[str]:
        self.wait_with_timeout(30).until(lambda d: self.titles() == expected,
                                         message=f"The Files list reads {self.titles()}, expected {expected}")
        return self.titles()

    def move(self, title: str, direction: str):
        """direction: 'Move up' or 'Move down'."""
        self.click_until((By.XPATH, L.MOVE.format(title=title, direction=direction)), lambda d: True,
                         message=f"'{direction}' on {title!r} could not be pressed")
        return self

    def remove(self, title: str):
        self.click_until((By.XPATH, L.DELETE.format(title=title)), EC.element_to_be_clickable(L.CONFIRM_DELETE),
                         message=f"Delete on {title!r} never asked to confirm")
        self.driver.find_element(*L.CONFIRM_DELETE).click()
        self.wait_with_timeout(30).until(lambda d: title not in self.titles(), message=f"{title!r} is still listed after Delete")
        return self
