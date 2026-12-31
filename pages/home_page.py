# pages/home_page.py
from __future__ import annotations

import os
from urllib.parse import urljoin
import time
from dotenv import load_dotenv
from typing import Union

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    ElementClickInterceptedException,
    WebDriverException
)
from selenium.webdriver import ActionChains
from pages.base_page import BasePage

# email -> cookies of the last real login in this process (one per xdist worker, memory only, never written to disk)
_SESSIONS: dict[str, list[dict]] = {}


def has_saved_session(email: str) -> bool:
    return os.getenv("REUSE_LOGIN", "1") != "0" and email in _SESSIONS

# ─── Consumer‐flow imports (PLACE YOUR ORIGINAL IMPORTS HERE) ─────────────────────
#
from locators.homepage_locators import HomepageLocators
from pages.consumer.about_page import AboutPage
from pages.consumer.dataset_page import DatasetPage
from pages.consumer.publishers_page import PublishersPage
from pages.consumer.publisher_detail_page import PublisherDetailPage
from pages.consumer.sectors_page import SectorsPage
from pages.consumer.usecase_page import UseCasePage

# ────────────────────────────────────────────────────────────────────────────────

# ─── Provider‐flow imports ────────────────────────────────────────────────────────
from locators.provider.login_locators             import LoginLocators
from pages.provider.login_page                    import LoginPage
from pages.provider.provider_home_page             import ProviderHomePage
from locators.provider.provider_homepage_locators  import ProviderHomepageLocators
# ────────────────────────────────────────────────────────────────────────────────

# ─── Load environment variables once ───────────────────────────────────────────────
load_dotenv()
# BASE_URL      = os.getenv("BASE_URL")
# TEST_EMAIL    = os.getenv("TEST_EMAIL")
# TEST_PASSWORD = os.getenv("TEST_PASSWORD")
# ────────────────────────────────────────────────────────────────────────────────


class HomePage(BasePage):
    """


    Contains:
      1) Consumer‐flow navigation methods (e.g. go_to_about, go_to_all_data_page, etc.)
      2) A unified go_to_login(...) for consumer vs provider login
    """

    def __init__(self, driver, base_url):
        super().__init__(driver)  # Initialize BasePage with self.wait
        self.url = base_url.rstrip("/") + "/"
        
    def load(self) -> None:
        """Navigate to the site root once."""
        self.driver.get(os.getenv("HOME_URL_DEV"))
        self.wait_with_timeout(10).until(lambda d: d.execute_script("return document.readyState") == "complete")
        self.dismiss_tour_popup()

    def dismiss_tour_popup(self, timeout: int = 3) -> None:
        """
        Dismiss the tour popup using multiple strategies.
        Safe to call even if popup doesn't exist.
        """
        # The tour is not mounted on dev or prod (TourGuide is commented out in
        # the frontend), so look once without waiting.
        if not self.present_now(HomepageLocators.SKIP_TOUR_BUTTON):
            return
        try:
            skip_btn = self.wait_with_timeout(timeout).until(
                EC.presence_of_element_located(HomepageLocators.SKIP_TOUR_BUTTON)
            )

            # Try JavaScript click first (most reliable)
            try:
                self.driver.execute_script("arguments[0].click();", skip_btn)
                time.sleep(0.5)
            except Exception:
                # Fallback to regular click
                try:
                    skip_btn.click()
                    time.sleep(0.5)
                except Exception:
                    pass

            # If popup still exists, forcefully remove it from DOM
            try:
                popup_elements = self.driver.find_elements(*HomepageLocators.SKIP_TOUR_BUTTON)
                if popup_elements:
                    self.driver.execute_script("""
                        var skipBtn = arguments[0];
                        var modal = skipBtn.closest('div[role="dialog"]') ||
                                    skipBtn.closest('div[class*="modal"]') ||
                                    skipBtn.closest('div[class*="Modal"]') ||
                                    skipBtn.parentElement.parentElement;
                        if (modal) modal.remove();
                        skipBtn.remove();
                    """, popup_elements[0])
                    time.sleep(0.5)
            except Exception:
                pass

            time.sleep(0.5)

        except (TimeoutException, Exception):
            # Popup doesn't exist or other non-critical error
            pass

    def is_loaded(self, timeout: int = 5) -> bool:
        """
        Returns True once the login‐form container is visible.
        We wait on the FORM locator.
        """
        try:
            self.wait_with_timeout(timeout).until(
            EC.visibility_of_element_located(HomepageLocators.ICON)
            )
            return True
        except TimeoutException:
            return False
    
    # ─── Consumer‐flow navigation methods ───────────────────────────────────────────

    def go_to_about(self) -> AboutPage:
        self.dismiss_tour_popup()  # Ensure popup is gone before clicking
        btn = self.wait_with_timeout(10).until(
            EC.element_to_be_clickable(HomepageLocators.TAB_ABOUT)
        )
        btn.click()

        # Wait for URL to change to about page
        self.wait_with_timeout(10).until(
            lambda driver: "/about" in driver.current_url
        )
        time.sleep(1)  # Brief pause for page to start rendering

        return AboutPage(self.driver)

    def go_to_all_data_page(self) -> DatasetPage:
        self.dismiss_tour_popup()  # Ensure popup is gone before clicking

        try:
            bann = self.wait_with_timeout(10).until(
                EC.element_to_be_clickable((By.ID, "cookieConsentAccept"))
            )
            bann.click()
        except TimeoutException:
            pass

        try:
            btn = self.wait_with_timeout(5).until(
                EC.element_to_be_clickable(HomepageLocators.TAB_DATASETS)
            )
            btn.click()
        except TimeoutException:
            # Fallback: dev site uses EXPLORE dropdown instead of direct Datasets link
            try:
                explore = self.wait_with_timeout(5).until(
                    EC.element_to_be_clickable((By.XPATH, "//header//nav//button[contains(., 'Explore') or contains(., 'EXPLORE')]"))
                )
                explore.click()
                time.sleep(1)
                datasets_link = self.wait_with_timeout(5).until(
                    EC.element_to_be_clickable((By.XPATH, "//a[contains(@href, '/datasets')]"))
                )
                datasets_link.click()
            except TimeoutException:
                # Last resort: navigate directly
                self.driver.get(self.url.rstrip('/') + '/datasets')

        # Wait for URL to change to datasets page
        self.wait_with_timeout(10).until(
            lambda driver: "/datasets" in driver.current_url
        )
        time.sleep(1)  # Brief pause for page to start rendering

        return DatasetPage(self.driver)

    def go_to_publishers(self) -> PublishersPage:
        self.dismiss_tour_popup()  # Ensure popup is gone before clicking
        btn = self.wait_with_timeout(10).until(
            EC.element_to_be_clickable(HomepageLocators.TAB_PUBLISHERS)
        )
        btn.click()

        # Wait for URL to change to publishers page
        self.wait_with_timeout(10).until(
            lambda driver: "/publishers" in driver.current_url
        )
        time.sleep(1)  # Brief pause for page to start rendering

        return PublishersPage(self.driver)

    def go_to_sectors(self) -> SectorsPage:
        self.dismiss_tour_popup()  # Ensure popup is gone before clicking
        btn = self.wait_with_timeout(10).until(
            EC.element_to_be_clickable(HomepageLocators.TAB_SECTORS)
        )
        btn.click()

        # Wait for URL to change to sectors page
        self.wait_with_timeout(10).until(
            lambda driver: "/sectors" in driver.current_url
        )
        time.sleep(1)  # Brief pause for page to start rendering

        return SectorsPage(self.driver)

    def go_to_usecases(self) -> UseCasePage:
        self.dismiss_tour_popup()  # Ensure popup is gone before clicking
        btn = self.wait_with_timeout(10).until(
            EC.element_to_be_clickable(HomepageLocators.TAB_USECASES)
        )
        btn.click()

        # Wait for URL to change to usecases page
        self.wait_with_timeout(10).until(
            lambda driver: "/usecases" in driver.current_url
        )
        time.sleep(1)  # Brief pause for page to start rendering

        return UseCasePage(self.driver)

    def is_icon_visible(self, timeout: int = 10) -> bool:
        """TC_HOM_01: Wait for the platform icon (logo) to be visible."""
        self.dismiss_tour_popup()  # Ensure popup doesn't block visibility check
        self.wait_with_timeout(timeout).until(
            EC.visibility_of_element_located(HomepageLocators.ICON)
        )
        return True

    # ────────────────────────────────────────────────────────────────────────────────


    # ─── Provider‐flow login method ──────────────────────────────────────────────────

    def _login_from_cached_session(self, email: str) -> bool:
        """Load this worker's saved cookies for `email` instead of a Keycloak login.

        Only returns True once the provider header is visible and the site can
        still renew the session: 30 minutes after the login it no longer can, and
        the dashboard then shows its header but no cards. A rejected or expired
        cookie drops the cache entry and returns False so the caller logs in for
        real and refreshes it.
        """
        cookies = _SESSIONS.get(email)
        if not cookies:
            return False
        url = self.url
        if not self.driver.current_url.startswith(url):
            # Cookies can only be set on the site's own origin; a tiny file gets
            # the browser there without paying for the homepage.
            self.driver.get(urljoin(url, "/robots.txt"))
        self.driver.delete_all_cookies()
        for c in cookies:
            try:
                # Without `domain` the cookie is host-only, as the site sets it.
                # With it Chrome keeps a second, domain-wide copy; once the
                # site refreshes the session both are sent and the server
                # answers 431 (request headers too large).
                self.driver.add_cookie({k: v for k, v in c.items() if k != "domain"})
            except WebDriverException:
                pass
        # A real login lands on /dashboard, the only page that shows the header.
        self.driver.get(urljoin(url, "/dashboard"))
        try:
            self.wait_with_timeout(10).until(
                EC.visibility_of_element_located(ProviderHomepageLocators.HEADER)
            )
            if self._session_is_live():
                return True
        except TimeoutException:
            pass
        _SESSIONS.pop(email, None)
        self.driver.delete_all_cookies()
        self.driver.get(url)
        return False

    def _session_is_live(self) -> bool:
        """False once the site could not renew this browser's sign-in with Keycloak."""
        session = self.driver.execute_async_script(
            "const done = arguments[0]; fetch('/api/auth/session').then(r => r.json()).then(done, () => done(null));")
        return bool(session and session.get("access_token") and not session.get("error"))

    def go_to_login(self, flow: str = "consumer", email: str|None = None, password: str|None = None, reuse_session: bool = True):
        provider = flow.lower() == "provider"
        email = (email or os.getenv("TEST_EMAIL")) if provider else email
        if provider and reuse_session and os.getenv("REUSE_LOGIN", "1") != "0" and email \
                and self._login_from_cached_session(email):
            return ProviderHomePage(self.driver)
        self.logout()

        # Dismiss tour popup if it's blocking the login button
        self.dismiss_tour_popup()

        if flow.lower() == "provider":
            try:
                self.wait.until(
                    EC.visibility_of_element_located(ProviderHomepageLocators.HEADER)
                )
                return ProviderHomePage(self.driver)
            except TimeoutException:
                pass

        try:
            login_btn = self.wait_with_timeout(10).until(
                EC.element_to_be_clickable(LoginLocators.LOGIN_BUTTON)
            )
            login_btn.click()
        except Exception:
            raise

        # Parallel workers all log in at once and the Keycloak redirect slows
        # down, so wait longer and tap once more before giving up.
        for attempt in range(2):
            try:
                self.wait_with_timeout(30).until(
                    EC.visibility_of_element_located(LoginLocators.FORM)
                )
                break
            except TimeoutException:
                if attempt:
                    raise AssertionError("Tapped LOGIN / SIGN UP twice, but the login form never appeared.")
                try:
                    btn = self.wait_with_timeout(10).until(EC.element_to_be_clickable(LoginLocators.LOGIN_BUTTON))
                    self.driver.execute_script("arguments[0].click();", btn)
                except TimeoutException:
                    pass  # the button is gone: the form may still be on its way

        login_page = LoginPage(self.driver)

        if flow.lower() == "provider":
            email = email or os.getenv("TEST_EMAIL")
            password = password or os.getenv("TEST_PASSWORD")
            login_page.login(email, password)
            self.wait_with_timeout(10).until(
                EC.visibility_of_element_located(ProviderHomepageLocators.HEADER)
            )
            if email:
                _SESSIONS[email] = self.driver.get_cookies()

            return ProviderHomePage(self.driver)

        return login_page

    # ────────────────────────────────────────────────────────────────────────────────

    # def test_login(driver, base_url, test_credentials):
    #     email, password = test_credentials
    #     home = HomePage(driver, base_url)
    #     home.go_to_login(flow="provider", email=email, password=password)

    def logout(self):
        # Nothing to click when this browser holds no session (a new browser,
        # or cookies just cleared): the avatar never appears, only the wait.
        if any("session-token" in c["name"] for c in self.driver.get_cookies()):
            self._click_logout()

        # 4. Always clear cookies/storage for total isolation
        self.driver.delete_all_cookies()
        self.driver.execute_script("window.localStorage.clear(); window.sessionStorage.clear();")
        self.driver.refresh()

    def sign_out(self):
        """Log Out from the avatar menu, as a user would. Raises if any step is missing."""
        self.wait.until(EC.element_to_be_clickable(HomepageLocators.LOGOUT_PROFILE_LOGO),
                        message="No profile chip to open: not signed in").click()
        self.wait.until(EC.element_to_be_clickable(HomepageLocators.LOGOUT),
                        message="The profile menu has no Log Out").click()
        self.wait_with_timeout(15).until(EC.visibility_of_element_located(HomepageLocators.LOGIN_SIGN_UP),
                                         message="LOGIN / SIGN UP never came back after Log Out")
        return self

    def signed_in_chip_shown(self) -> bool:
        return bool(self.driver.find_elements(*HomepageLocators.LOGOUT_PROFILE_LOGO))

    def _click_logout(self):
        try:
            # 1. Click the avatar/profile button
            avatar_btn = self.wait.until(
                EC.element_to_be_clickable(HomepageLocators.LOGOUT_PROFILE_LOGO)
            )
            avatar_btn.click()

            # 2. Click "Log Out" in the dropdown
            logout_btn = self.wait.until(
                EC.element_to_be_clickable(HomepageLocators.LOGOUT)
            )
            logout_btn.click()

            # 3. Optionally wait for login button to reappear (optional, adjust as needed)
            self.wait_with_timeout(10).until(
                EC.visibility_of_element_located((By.XPATH, "//button[contains(.,'LOGIN') or contains(.,'Sign Up')]"))
            )
        except Exception:
            pass
