# pages/provider/route_i_page.py
#
# Opens a dashboard route by URL, as a signed-in user typing it would, and reports
# what is wrong with it (error page, login redirect, missing content) as text.

import os

from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By

from locators.provider.route_i_locators import RouteILocators as R
from pages.base_page import BasePage
from pages.home_page import HomePage


class RouteIPage(BasePage):
    def text(self) -> str:
        """The page's main region, or the whole body when there is none (error pages have no layout)."""
        mains = self.driver.find_elements(*R.MAIN)
        return (mains[0] if mains else self.driver.find_element(By.TAG_NAME, "body")).text

    def open(self, url: str, expect=(), timeout: int = 45) -> str:
        """Load `url` and return the text once every string in `expect` shows (or as it stands after `timeout`s)."""
        self.driver.get(url)
        try:
            self.wait_with_timeout(timeout).until(lambda d: all(e in self.text() for e in expect))
        except TimeoutException:
            pass
        return self.text()

    def field_value(self, label: str, timeout: int = 30) -> str:
        """A labelled input's value, once the form has filled in (it loads after the page does)."""
        locator = (By.XPATH, R.FIELD.format(label=label))
        try:
            self.wait_with_timeout(timeout).until(
                lambda d: d.find_elements(*locator) and d.find_element(*locator).get_attribute("value")
            )
        except TimeoutException:
            pass
        found = self.driver.find_elements(*locator)
        return found[0].get_attribute("value") if found else f"<no field labelled {label!r}>"

    def check(self, url: str, expect=(), error_page=False, path=None, field=None) -> list:
        """Open `url`; return what is wrong with it. `path` is the URL tail it must settle on, `field` a (label, value) pair."""
        text = self.open(url, expect)
        problems = []
        here = self.driver.current_url.split("?")[0]
        if any(k in here for k in ("/login", "/auth", "keycloak")):
            problems.append(f"{url} sent the signed-in user to a login page ({here})")
        if path and not here.endswith(tuple([path] if isinstance(path, str) else path)):
            problems.append(f"{url} settled on {here}, expected it to end with {path}")
        if not error_page:
            problems += [f"{url} shows an error page ({bad!r})" for bad in R.ERROR_TEXT if bad in text]
        problems += [f"{url} does not show {e!r}; it shows: {text[:300]!r}" for e in expect if e not in text]
        if field:
            label, value = field
            got = self.field_value(label)
            if got != value:
                problems.append(f"{url}: field {label!r} holds {got!r}, the API has {value!r}")
        return problems

    def dashboard_base(self, base_url: str, scope: str, org_slug: str) -> str:
        """The dashboard's URL prefix: the organization's, or the signed-in user's own (read off the dashboard they are on, so open it first)."""
        if scope == "org":
            return f"{base_url}/dashboard/organization/{org_slug}"
        self.wait_with_timeout(30).until(lambda d: R.OWN_DASHBOARD.search(d.current_url))
        return base_url + R.OWN_DASHBOARD.search(self.driver.current_url).group(0)

    def sign_in_as(self, base_url: str, n: int):
        """Replace the browser's session with account `n`'s."""
        # The Keycloak session outlives the app's cookies and would sign the next login straight back in as the first account.
        self.driver.get(f"{os.environ['KEYCLOAK_URL'].rstrip('/')}/realms/{os.environ['KEYCLOAK_REALM']}/account")
        self.driver.delete_all_cookies()
        # Clear the app's cookies too: with them the next login clicks Log out first, which ends
        # the first account's Keycloak session and breaks the saved login its later tests reuse.
        self.driver.get(f"{base_url.rstrip('/')}/robots.txt")
        self.driver.delete_all_cookies()
        home = HomePage(self.driver, base_url)
        home.load()
        home.go_to_login(
            flow="provider", email=os.environ[f"TEST_EMAIL_{n}"], password=os.environ[f"TEST_PASSWORD_{n}"],
            reuse_session=False,
        )
        return self
