# pages/provider/route_k_page.py
#
# Opens a dashboard route by URL, as a signed-in user would, and reports what
# the route rendered. No assertions here.

from selenium.common.exceptions import TimeoutException

from locators.provider.route_k_locators import RouteKLocators as L
from pages.base_page import BasePage


class RouteKPage(BasePage):
    def body_text(self) -> str:
        return self.find(L.BODY).text

    def failure(self) -> str | None:
        """Why the current page is not a working route, or None."""
        url = self.driver.current_url
        if any(part in url for part in L.LOGIN_URL_PARTS):
            return f"redirected to a login page ({url})"
        text = self.body_text()
        for marker in L.ERROR_MARKERS:
            if marker in text:
                return f"shows {marker!r}"
        return None

    def open(self, url: str, expect: list[str], timeout: int = 60) -> str:
        """Load `url` and return the page text once every string in `expect` shows.

        Raises AssertionError naming the URL and the problem on an error page, a
        login redirect, or when the content does not appear in time.
        """
        self.driver.get(url)

        def ready(d):
            if self.failure():
                return True
            text = self.body_text()
            return text if all(e in text for e in expect) else False

        try:
            self.wait_with_timeout(timeout).until(ready)
        except TimeoutException:
            pass
        problem = self.failure()
        assert not problem, f"{url} {problem}; landed on {self.driver.current_url}"
        text = self.body_text()
        missing = [e for e in expect if e not in text]
        assert not missing, f"{url} (landed on {self.driver.current_url}) did not show {missing}; page text: {text[-900:]}"
        return text

    def input_value(self, locator) -> str:
        return self.wait_with_timeout(20).until(lambda d: d.find_element(*locator).get_attribute("value") or False)

    def wait_for_url_path(self, fragment: str, timeout: int = 30) -> str:
        self.wait_with_timeout(timeout).until(lambda d: fragment in d.current_url)
        return self.driver.current_url
