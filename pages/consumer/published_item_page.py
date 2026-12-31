# pages/consumer/published_item_page.py
#
# Read-only view of a published item as an anonymous visitor: open a detail or
# listing URL, then report what the page shows. Assertions live in the tests.

import time
from urllib.parse import urlencode

from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

from locators.consumer.published_item_locators import PublishedItemLocators as L
from pages.base_page import BasePage

DETAIL_PATHS = {"dataset": "datasets", "usecase": "usecases", "collaborative": "collaboratives", "aimodel": "aimodels",
                "publication": "publications", "event": "events"}


class PublishedItemPage(BasePage):

    def text(self) -> str:
        return self.find(L.BODY).text

    def _wait_text(self, predicate, timeout):
        try:
            WebDriverWait(self.driver, timeout).until(lambda d: predicate(self.text()))
            return True
        except TimeoutException:
            return False

    def page_value(self, name, timeout=0):
        """A global the page's own scripts may have set, or None.

        With `timeout`, keep looking that long: handlers such as an image's
        onerror run a moment after the page shows its text.
        """
        read = lambda d: d.execute_script("return window[arguments[0]] ?? null;", name)
        try:
            return WebDriverWait(self.driver, timeout, poll_frequency=0.25).until(read) if timeout else read(self.driver)
        except TimeoutException:
            return None

    def open_detail(self, base_url, kind, key, expect_text=None, timeout=30):
        """Open /<kind>/<id-or-slug>; wait until `expect_text` (if given) or a not-found message shows."""
        self.visit(f"{base_url.rstrip('/')}/{DETAIL_PATHS[kind]}/{key}")
        self._wait_text(
            lambda t: (expect_text is not None and expect_text in t) or any(n in t for n in L.NOT_FOUND_TEXTS), timeout
        )
        return self

    def open_listing(self, base_url, path, timeout=30, **params):
        query = f"?{urlencode(params)}" if params else ""
        self.visit(f"{base_url.rstrip('/')}/{path}{query}")
        self._wait_text(lambda t: any(s in t for s in L.LISTING_SETTLED_TEXTS), timeout)
        return self

    def open_tab(self, name):
        tab = self.find((By.XPATH, L.TAB.format(name)))
        self.driver.execute_script("arguments[0].scrollIntoView({block:'center'})", tab)
        # The page shifts while it loads, so a real click can land on the panel above the tab: click it from the page.
        self.driver.execute_script("arguments[0].click();", tab)
        return self

    def shows(self, text, timeout=10) -> bool:
        return self._wait_text(lambda t: text in t, timeout)

    def is_not_found(self) -> bool:
        return any(n in self.text() for n in L.NOT_FOUND_TEXTS)

    def aria_labels(self) -> list[str]:
        return [e.get_attribute("aria-label") for e in self.finds(L.LABELLED)]

    def external_links(self) -> list[str]:
        return [a.get_attribute("href") for a in self.driver.find_elements(*L.EXTERNAL_LINKS)]

    def explore_sections(self) -> dict:
        """A collaborative's "Explore" sections in page order: {section id: heading}, e.g. {"events": "Events · 1"}."""
        self.find(L.EXPLORE)
        return {e.get_attribute("id"): " ".join(e.find_element(By.TAG_NAME, "h3").text.split())
                for e in self.driver.find_elements(*L.EXPLORE_SECTIONS)}

    def explore_links(self, section) -> list[str]:
        """The pages the cards of one "Explore" section link to, each once."""
        links = self.driver.find_elements(By.XPATH, L.EXPLORE_LINKS.format(section=section))
        return list(dict.fromkeys(a.get_attribute("href") for a in links))

    def open_first_result(self, path, timeout=30):
        """Click the listing's first /<path>/ result and wait for its cover's Back control."""
        link = self.find((By.XPATH, L.RESULT_LINK.format(path=path)))
        self.driver.execute_script("arguments[0].scrollIntoView({block:'center'})", link)
        self.driver.execute_script("arguments[0].click()", link)
        WebDriverWait(self.driver, timeout).until(lambda d: f"/{path}/" in d.current_url)
        self.find(L.COVER_BACK)
        return self

    def has_result(self, path) -> bool:
        return bool(self.driver.find_elements(By.XPATH, L.RESULT_LINK.format(path=path)))

    def click_back(self, timeout=20) -> str:
        """Press the cover's Back control; return the URL it lands on."""
        before = self.driver.current_url
        # A script click: while the page settles, its container can cover the control and a native click is refused.
        self.driver.execute_script("arguments[0].click();", self.find(L.COVER_BACK))
        WebDriverWait(self.driver, timeout).until(lambda d: d.current_url != before, message="Back did not leave the page")
        return self.driver.current_url

    def listing_shows(self, base_url, path, text, present=True, attempts=4, **params) -> bool:
        """Reload the listing until `text` is (or is no longer) on it; search indexing lags a little."""
        for _ in range(attempts):
            self.open_listing(base_url, path, **params)
            if (text in self.text()) == present:
                return True
            time.sleep(5)
        return False

    def open_detail_without_history(self, base_url, kind, key, expect_text=None, timeout=30):
        """Open a detail page in a fresh tab, as a shared link does: the tab has no earlier page to go back to."""
        # window.open, not a new tab plus get(): get() leaves the tab's about:blank behind as a history entry.
        self.driver.execute_script("window.open(arguments[0])", f"{base_url.rstrip('/')}/{DETAIL_PATHS[kind]}/{key}")
        self.driver.switch_to.window(self.driver.window_handles[-1])
        self._wait_text(
            lambda t: (expect_text is not None and expect_text in t) or any(n in t for n in L.NOT_FOUND_TEXTS), timeout
        )
        return self

    def history_length(self) -> int:
        return self.driver.execute_script("return window.history.length;")

    def result_hrefs(self, path) -> list:
        """Result card links in page order, each once."""
        return list(dict.fromkeys(a.get_attribute("href") for a in self.driver.find_elements(By.XPATH, L.RESULT_LINK.format(path=path))))

    def first_result_logo(self, path):
        """(href, alt) of the first result card's publisher logo (not the sector icon), alt None if no such img."""
        link = self.find((By.XPATH, L.FIRST_RESULT_LINK.format(path=path)))
        href = link.get_attribute("href")
        imgs = link.find_elements(By.XPATH, L.NON_SECTOR_LOGO_IMG)
        return href, (imgs[0].get_attribute("alt") if imgs else None)
