# pages/consumer/route_x_rich_text_page.py
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from locators.consumer.route_x_rich_text_locators import RichTextLocators as L
from pages.base_page import BasePage
from pages.consumer.dataset_detail_page import DatasetDetailPage


class RichTextPage(BasePage):
    """Rendered rich text on the public collaborative, dataset and AI model pages."""

    def _html(self, locator, timeout=15):
        WebDriverWait(self.driver, timeout).until(EC.presence_of_element_located(locator))
        return self.driver.find_element(*locator).get_attribute("innerHTML")

    def collaborative_about_html(self, base_url, slug):
        self.visit(f"{base_url.rstrip('/')}/collaboratives/{slug}")
        return self._html(L.COLLABORATIVE_ABOUT)

    def dataset_about_html(self, base_url, dataset_id):
        DatasetDetailPage(self.driver, timeout=30).open(base_url, dataset_id, "#metadata").open_tab("metadata")
        return self._html(L.DATASET_ABOUT)

    def aimodel_about_html(self, base_url, slug):
        self.visit(f"{base_url.rstrip('/')}/aimodels/{slug}")
        return self._html(L.AIMODEL_ABOUT)

    def global_set(self, name):
        return self.driver.execute_script("return window[arguments[0]] !== undefined", name)
