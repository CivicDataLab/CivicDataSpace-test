# pages/consumer/route_n_chart_page.py
#
# /chart as a visitor sees it. Reports what is drawn; assertions live in the tests.

from selenium.webdriver.support.ui import WebDriverWait

from locators.consumer.route_n_chart_locators import RouteNChartLocators as L
from pages.base_page import BasePage


class RouteNChartPage(BasePage):

    def open(self, base_url, timeout=30):
        self.visit(f"{base_url.rstrip('/')}/chart")
        WebDriverWait(self.driver, timeout).until(
            lambda d: len(d.find_elements(*L.CHARTS)) >= 3 and len(d.find_elements(*L.MAP_REGIONS)) >= 1,
            message="/chart never finished drawing its charts and map")
        return self

    def chart_count(self) -> int:
        return len(self.driver.find_elements(*L.CHARTS))

    def chart_labels(self) -> list:
        return [t.get_attribute("textContent") for t in self.driver.find_elements(*L.CHART_TEXT)]

    def map_count(self) -> int:
        return len(self.driver.find_elements(*L.MAP))

    def map_region_count(self) -> int:
        return len(self.driver.find_elements(*L.MAP_REGIONS))

    def share_button_count(self) -> int:
        return len(self.driver.find_elements(*L.SHARE_BUTTONS))
