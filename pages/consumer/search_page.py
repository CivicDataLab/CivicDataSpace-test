# pages/consumer/search_page.py
#
# The unified /search page as an anonymous visitor reaches it: typed into the
# home page search bar. Reports what the page shows; assertions live in the tests.

import re

from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait

from locators.consumer.search_locators import SearchLocators as L
from pages.base_page import BasePage


class SearchPage(BasePage):

    def search_from_home(self, base_url, text, timeout=30):
        self.visit(base_url.rstrip("/") + "/")
        self.clear_and_type(L.HOME_SEARCH_BAR, text).send_keys(Keys.ENTER)
        WebDriverWait(self.driver, timeout).until(lambda d: "/search" in d.current_url, message="search did not open /search")
        WebDriverWait(self.driver, timeout).until(lambda d: self.tab_counts().get("All") is not None,
                                                  message="/search never showed its All(N) tab")
        return self

    def tab_counts(self) -> dict:
        text = self.driver.find_element(*L.BODY).text
        return {m[0]: int(m[1]) for m in re.findall(L.TAB_COUNT, text, re.M)}

    def result_hrefs(self) -> set:
        return {a.get_attribute("href") for a in self.driver.find_elements(*L.RESULT_LINKS)}

    def open_type(self, base_url, types, timeout=30):
        """Open /search narrowed to one type, as the AI Models breadcrumb does."""
        self.visit(f"{base_url.rstrip('/')}/search?types={types}")
        WebDriverWait(self.driver, timeout).until(lambda d: self.result_hrefs(), message=f"/search?types={types} listed nothing")
        return self

    def open_first_result(self, path, timeout=30):
        """Click the first /<path>/ result; return its href once the page has navigated there."""
        link = next(a for a in self.driver.find_elements(*L.RESULT_LINKS) if f"/{path}/" in (a.get_attribute("href") or ""))
        href = link.get_attribute("href")
        self.driver.execute_script("arguments[0].scrollIntoView({block:'center'})", link)
        self.driver.execute_script("arguments[0].click()", link)
        WebDriverWait(self.driver, timeout).until(lambda d: d.current_url.split("?")[0] == href.split("?")[0],
                                                  message=f"clicking {href} did not open it")
        return href

    def text(self) -> str:
        return self.driver.find_element(*L.BODY).text

    def shows(self, text, timeout=30) -> bool:
        try:
            WebDriverWait(self.driver, timeout).until(lambda d: text in self.text())
            return True
        except TimeoutException:
            return False
