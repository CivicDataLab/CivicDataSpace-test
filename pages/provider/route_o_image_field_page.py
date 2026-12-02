# pages/provider/route_o_image_field_page.py

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC

from locators.provider.route_o_locators import RouteOImageLocators as L
from pages.base_page import BasePage


class ImageFieldPage(BasePage):
    """A wizard's labelled image fields (collaborative About: 'Cover Image', 'Logo')."""

    def has_image(self, label: str | None = None, timeout: int = 20) -> bool:
        xpath = L.REMOVE.format(label=label) if label else L.SOLE_REMOVE
        return self.is_visible((By.XPATH, xpath), timeout=timeout)

    def remove(self, label: str | None = None):
        """Press Remove once (the image may reappear if the save is refused, so no wait on it).

        Without a label, the page's only Remove button (the use case Builder's thumbnail).
        """
        xpath = L.REMOVE.format(label=label) if label else L.SOLE_REMOVE
        button = self.wait.until(EC.element_to_be_clickable((By.XPATH, xpath)))
        self.driver.execute_script("arguments[0].scrollIntoView({block:'center'});", button)
        button.click()
        return self
