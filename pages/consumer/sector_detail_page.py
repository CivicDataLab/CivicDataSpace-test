# pages/consumer/sector_detail_page.py
#
# A sector page as a visitor reaches it: /sectors, then the sector's card.
# Reports what the page shows; assertions live in the tests.

from urllib.parse import urlparse

from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait

from locators.consumer.sector_detail_locators import SectorDetailLocators as L
from pages.base_page import BasePage


def _slug(href):
    return urlparse(href).path.rstrip("/").rsplit("/", 1)[-1]


class SectorDetailPage(BasePage):

    def open_listing(self, base_url):
        self.visit(f"{base_url.rstrip('/')}/sectors")
        self.finds(L.SECTOR_CARDS)
        return self

    def listed_sector_slugs(self) -> set:
        return {_slug(a.get_attribute("href")) for a in self.driver.find_elements(*L.SECTOR_CARDS)}

    def open_sector(self, slug, timeout=30):
        card = self.find((By.XPATH, L.SECTOR_CARD.format(slug=slug)))
        self.driver.execute_script("arguments[0].scrollIntoView({block:'center'})", card)
        self.driver.execute_script("arguments[0].click()", card)
        WebDriverWait(self.driver, timeout).until(lambda d: f"/sectors/{slug}" in d.current_url)
        WebDriverWait(self.driver, timeout).until(lambda d: d.find_elements(*L.DATASET_LINKS),
                                                  message=f"/sectors/{slug} never listed a dataset")
        return self

    def text(self) -> str:
        return self.driver.find_element(*L.BODY).text

    def dataset_slugs(self) -> list:
        """Dataset card slugs in page order, each once."""
        return list(dict.fromkeys(_slug(a.get_attribute("href")) for a in self.driver.find_elements(*L.DATASET_LINKS)))

    def sector_slugs_in_order(self) -> list:
        return [_slug(a.get_attribute("href")) for a in self.driver.find_elements(*L.SECTOR_CARDS)]

    def sector_slugs_when(self, settled, timeout=15) -> list:
        """The listed slugs once `settled(slugs)` holds, or as they are when `timeout` runs out."""
        try:
            WebDriverWait(self.driver, timeout).until(lambda d: settled(self.sector_slugs_in_order()))
        except TimeoutException:
            pass
        return self.sector_slugs_in_order()

    def sort_sectors_by(self, label):
        self.click(L.SORT_TRIGGER)
        self.js_click((By.XPATH, L.SORT_OPTION.format(label=label)))  # a plain click on the lower options is intercepted
        return self

    def search_sectors(self, text):
        box = self.find(L.SEARCH_INPUT)
        box.send_keys(text)
        box.send_keys(Keys.ENTER)
        return self
