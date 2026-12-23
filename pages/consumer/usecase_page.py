# pages/consumer/usecase_page.py
import time

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
import requests
from tests.api.client import download_status
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.support.ui import WebDriverWait
from pages.base_page import BasePage
from locators.consumer.usecase_locators import UseCaseLocators

class UseCasePage(BasePage):
    """Interactions on the Use Cases tab / page."""

    def is_loaded(self) -> bool:
        """Wait for 'Our Use Cases' header to be visible."""
        return self.find(UseCaseLocators.HEADER).is_displayed()

    def has_cards(self):
        """Wait for usecase cards to be present, then return them."""
        return self.finds(UseCaseLocators.CARD)

    # pages/consumer/usecase_page.py

    def download_first_associated_dataset(self, usecase_index: int = 0, dataset_index: int = 0):
        cards = self.driver.find_elements(*UseCaseLocators.UC_FIRST_CARD)
        if len(cards) <= usecase_index:
            return None  # Not enough use cases
        # ... the rest is unchanged
        sector_link = self.wait.until(
            EC.element_to_be_clickable(
                (By.XPATH, f"({UseCaseLocators.UC_FIRST_CARD[1]})[{usecase_index + 1}]")
            )
        )
        self.driver.execute_script("arguments[0].scrollIntoView({block:'center'}); arguments[0].click();", sector_link)
        datasets = self.driver.find_elements(*UseCaseLocators.UC_DATASET_FIRST_CARD)
        if len(datasets) <= dataset_index:
            return None  # Not enough datasets
        dataset_card = self.wait.until(
            EC.element_to_be_clickable(
                (By.XPATH, f"({UseCaseLocators.UC_DATASET_FIRST_CARD[1]})[{dataset_index + 1}]")
            )
        )
        self.driver.execute_script("arguments[0].scrollIntoView({block:'center'}); arguments[0].click();", dataset_card)
        download_link = self.wait.until(
            EC.element_to_be_clickable(UseCaseLocators.DOWNLOAD_LINK)
        )
        href = download_link.get_attribute("href")
        status = download_status(href)
        return (href, status)

    # ── Use case detail page ─────────────────────────────────────────────────

    def open_detail(self, base_url: str, usecase_id):
        """Open /usecases/<id>, wait for the page, and return the cover title ("" on the old layout).

        Neither content section is always present, so the wait accepts the title
        or either section heading.
        """
        self.visit(f"{base_url.rstrip('/')}/usecases/{usecase_id}")
        self.find(UseCaseLocators.DETAIL_SECTION_HEADING)
        titles = self.finds(UseCaseLocators.DETAIL_TITLE)
        return titles[0].text if titles else ""

    def has_dashboards_section(self, timeout: int = 10) -> bool:
        try:
            WebDriverWait(self.driver, timeout).until(
                EC.presence_of_element_located(UseCaseLocators.DETAIL_DASHBOARDS_HEADING)
            )
            return True
        except TimeoutException:
            return False

    def has_datasets_section(self, timeout: int = 10) -> bool:
        try:
            WebDriverWait(self.driver, timeout).until(
                EC.presence_of_element_located(UseCaseLocators.DETAIL_DATASETS_HEADING)
            )
            return True
        except TimeoutException:
            return False

    def dashboards_section_hidden(self, timeout: int = 15) -> bool:
        """True once no dashboards heading is shown.

        While its query is in flight the redesign shows the heading over a spinner and
        drops it only if nothing is embeddable, so wait for it to go.
        """
        try:
            WebDriverWait(self.driver, timeout).until(
                EC.invisibility_of_element_located(UseCaseLocators.DETAIL_DASHBOARDS_HEADING)
            )
            return True
        except TimeoutException:
            return False

    def embedded_dashboards(self):
        """[{title, src}] for each dashboard iframe on the detail page."""
        frames = self.finds(UseCaseLocators.DETAIL_DASHBOARD_IFRAME)
        return [{"title": f.get_attribute("title"), "src": f.get_attribute("src")} for f in frames]

    def dashboards_render_before_datasets(self) -> bool:
        dash = self.find(UseCaseLocators.DETAIL_DASHBOARDS_HEADING)
        datasets = self.find(UseCaseLocators.DETAIL_DATASETS_HEADING)
        return self.driver.execute_script(
            "return !!(arguments[0].compareDocumentPosition(arguments[1]) & Node.DOCUMENT_POSITION_FOLLOWING);",
            dash, datasets,
        )

    # ── cover, story rail, dataset cards, topic chips (DataSpaceFrontend #512) ──

    def cover(self):
        """{back (its label), meta, publisher: {name, kind, href}} read from the cover."""
        publisher = self.find(UseCaseLocators.COVER_PUBLISHER)
        spans = publisher.find_elements(By.XPATH, ".//span/span")
        return {
            "back": self.find(UseCaseLocators.COVER_BACK).get_attribute("textContent").strip(),
            "meta": self.driver.find_element(*UseCaseLocators.COVER_META).get_attribute("textContent").strip(),
            "publisher": {
                "name": spans[0].get_attribute("textContent").strip(),
                "kind": spans[1].get_attribute("textContent").strip(),
                "href": publisher.get_attribute("href"),
            },
        }

    def story_body_html(self, timeout: int = 15) -> str:
        """Rendered innerHTML of the use case's story body (the `summary` field,
        passed through RichTextRenderer/sanitizeRichText)."""
        WebDriverWait(self.driver, timeout).until(EC.presence_of_element_located(UseCaseLocators.STORY_BODY))
        return self.driver.find_element(*UseCaseLocators.STORY_BODY).get_attribute("innerHTML")

    def contents_links(self):
        """[(label, href)] in the story rail's Contents list."""
        return [(a.get_attribute("textContent").strip(), a.get_attribute("href")) for a in self.finds(UseCaseLocators.CONTENTS_LINKS)]

    def jump_to_story_heading(self, label):
        """Click a Contents link; return (url hash, text of the element with that id) once the hash changes."""
        link = next(a for a in self.finds(UseCaseLocators.CONTENTS_LINKS) if a.get_attribute("textContent").strip() == label)
        target = link.get_attribute("href").split("#", 1)[1]
        link.click()
        self.wait.until(lambda d: d.execute_script("return decodeURIComponent(window.location.hash)") == "#" + target)
        heading = self.driver.find_element(By.ID, target)
        return target, " ".join(heading.get_attribute("textContent").split())

    def contributors(self):
        """[(name, href)] in the story rail's Contributors list."""
        return [
            (a.find_element(By.XPATH, ".//p[1]").get_attribute("textContent").strip(), a.get_attribute("href"))
            for a in self.finds(UseCaseLocators.CONTRIBUTOR_LINKS)
        ]

    def dataset_cards(self):
        """[(href, card text)] for the 'Datasets behind this story' cards."""
        return [(a.get_attribute("href"), a.get_attribute("textContent").strip()) for a in self.finds(UseCaseLocators.DATASET_CARD_LINKS)]

    def open_dataset_card(self, index):
        """Click a dataset card; return the href it pointed at."""
        card = self.finds(UseCaseLocators.DATASET_CARD_LINKS)[index]
        href = card.get_attribute("href")
        card.click()
        return href

    def topic_chips(self, group_title):
        """[(chip name, href)] in a TopicBar group. SDG badges have no text, so
        their name is the link's aria-label."""
        return [
            (a.get_attribute("textContent").strip() or (a.get_attribute("aria-label") or "").strip(), a.get_attribute("href"))
            for a in self.finds(UseCaseLocators.topic_links(group_title))
        ]

    def unloaded_chip_images(self, group_title, timeout=30):
        """src of every image in a TopicBar group's chips that didn't load.
        The images are lazy, so each is scrolled into view first."""
        loaded = "return arguments[0].complete && arguments[0].naturalWidth > 0"
        missing = []
        for a in self.finds(UseCaseLocators.topic_links(group_title)):
            for img in a.find_elements(By.TAG_NAME, "img"):
                self.driver.execute_script("arguments[0].scrollIntoView({block:'center'})", img)
                try:
                    WebDriverWait(self.driver, timeout).until(lambda d: d.execute_script(loaded, img))
                except TimeoutException:
                    missing.append(img.get_attribute("src"))
        return missing

    # ── JusticeHub embed (DataSpaceFrontend #492) ───────────────────────────

    def justicehub_theme_preloaded(self, timeout: int = 10) -> dict:
        """Which of the JusticeHub theme preload/preconnect links are present.

        Each check gets its own short wait rather than the page's default 15s,
        so a genuinely-missing link (the pre-#492 behaviour) fails fast instead
        of stalling three times in a row.
        """
        def present(locator):
            try:
                WebDriverWait(self.driver, timeout).until(
                    EC.presence_of_element_located(locator)
                )
                return True
            except TimeoutException:
                return False

        return {
            "preconnect": present(UseCaseLocators.JUSTICEHUB_PRECONNECT),
            "preload_css": present(UseCaseLocators.JUSTICEHUB_PRELOAD_CSS),
            "preload_logo": present(UseCaseLocators.JUSTICEHUB_PRELOAD_LOGO),
        }

    def justicehub_embed_becomes_ready(self, timeout: int = 12) -> bool:
        """Poll the JusticeHub wrapper's aria-busy until it reads "false".

        Returns False (never raises) if the wrapper never appears or never
        clears aria-busy within `timeout` seconds -- i.e. the spinner never
        actually goes away, which is the failure mode this guards against.
        """
        from selenium.common.exceptions import NoSuchElementException

        def is_ready(driver):
            try:
                el = driver.find_element(*UseCaseLocators.JUSTICEHUB_EMBED_WRAPPER)
            except NoSuchElementException:
                return False
            return el.get_attribute("aria-busy") == "false"

        try:
            WebDriverWait(self.driver, timeout).until(is_ready)
            return True
        except TimeoutException:
            return False
