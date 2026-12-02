# pages/consumer/search_page.py
#
# The unified /search page as an anonymous visitor reaches it: typed into the
# home page search bar. Reports what the page shows; assertions live in the tests.

import re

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
