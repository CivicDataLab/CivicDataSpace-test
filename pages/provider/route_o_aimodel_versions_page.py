# pages/provider/route_o_aimodel_versions_page.py

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC

from locators.provider.route_o_locators import RouteOVersionLocators as L
from pages.base_page import BasePage


class AIModelVersionsPage(BasePage):
    """The AI model editor's Versions step: remove a version or an access method (actions only)."""

    def press(self, label: str):
        locator = (By.XPATH, L.BY_LABEL.format(label=label))
        self.click_until(locator, EC.visibility_of_element_located(L.ALERT) if label.startswith("Remove") else (lambda d: True),
                         message=f"'{label}' never did anything")
        return self

    def alert_text(self) -> str:
        return self.find(L.ALERT).text

    def answer_alert(self, label: str):
        self.click_until((By.XPATH, L.ALERT_BUTTON.format(label=label)), EC.invisibility_of_element_located(L.ALERT),
                         message=f"The dialog stayed open after '{label}'")
        return self

    def version_listed(self, version: str, timeout: int = 15) -> bool:
        return self.is_visible((By.XPATH, L.LISTED_VERSION.format(version=version)), timeout=timeout)
