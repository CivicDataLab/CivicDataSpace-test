# pages/consumer/publisher_org_page.py
#
# A publisher's public page (organisation or individual) as a visitor reaches it: /publishers, then the
# publisher's card. Reports what the page shows; assertions live in the tests.

import re

from selenium.common.exceptions import TimeoutException
from selenium.webdriver.support.ui import WebDriverWait

from locators.consumer.publisher_org_locators import PublisherOrgLocators as L
from pages.base_page import BasePage


class PublisherOrgPage(BasePage):

    def open_listing(self, base_url):
        self.visit(f"{base_url.rstrip('/')}/publishers")
        self.finds(L.ORG_CARDS)
        return self

    def org_card_hrefs(self) -> list:
        return [a.get_attribute("href") for a in self.driver.find_elements(*L.ORG_CARDS)]

    def individual_card_hrefs(self) -> list:
        return [a.get_attribute("href") for a in self.driver.find_elements(*L.INDIVIDUAL_CARDS)]

    def open_card(self, href, timeout=30):
        cards = self.driver.find_elements(*L.ORG_CARDS) + self.driver.find_elements(*L.INDIVIDUAL_CARDS)
        card = next(a for a in cards if a.get_attribute("href") == href)
        self.driver.execute_script("arguments[0].scrollIntoView({block:'center'})", card)
        self.driver.execute_script("arguments[0].click()", card)
        WebDriverWait(self.driver, timeout).until(lambda d: d.current_url == href, message=f"card did not open {href}")
        WebDriverWait(self.driver, timeout).until(lambda d: self.counts(), message=f"{href} never showed its counts")
        return self

    def text(self) -> str:
        return self.driver.find_element(*L.BODY).text

    def counts(self) -> dict:
        """{'Datasets': 12, 'Use Cases': 1, 'Sectors': 2} from the header facts."""
        return {label.rstrip("s") + "s": int(n) for n, label in re.findall(L.COUNT_LINE, self.text(), re.M)}

    def open_datasets_tab(self, expected, timeout=30):
        """Show the Datasets tab and wait until `expected` dataset cards are listed."""
        tab = self.find(L.DATASETS_TAB)
        self.driver.execute_script("arguments[0].click()", tab)
        try:
            WebDriverWait(self.driver, timeout).until(lambda d: len(self.dataset_hrefs()) >= expected)
        except TimeoutException:  # the test reports the shortfall
            pass
        return self

    def dataset_hrefs(self) -> set:
        return {a.get_attribute("href") for a in self.driver.find_elements(*L.DATASET_LINKS)}

    def usecase_hrefs(self, expected=0, timeout=30) -> set:
        """Use case cards on the default Use Cases tab, once `expected` of them have shown."""
        try:
            WebDriverWait(self.driver, timeout).until(lambda d: len(d.find_elements(*L.USECASE_LINKS)) >= expected)
        except TimeoutException:  # the test reports the shortfall
            pass
        return {a.get_attribute("href") for a in self.driver.find_elements(*L.USECASE_LINKS)}
