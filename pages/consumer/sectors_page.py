# pages/consumer/sectors_page.py
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException
import requests
from tests.api.client import download_status
from pages.base_page import BasePage
from locators.consumer.sectors_locators import SectorsLocators

class SectorsPage(BasePage):
    """Interactions on the Sectors tab / page."""

    def is_loaded(self) -> bool:
        """Wait for the 'Our Sectors' header to be visible."""
        return self.find(SectorsLocators.HEADER).is_displayed()

    def has_cards(self):
        """Wait for sector cards to be present, then return them."""
        return self.finds(SectorsLocators.SEC_CARD)

    def download_first_associated_dataset(self, sector_index: int = 0, dataset_index: int = 0):
        """
        Click into the Nth sector, then the Mth dataset under it, grab the Download link,
        HEAD it, and assert both presence and HTTP‐200 in‐method.
        Returns (href, status_code).
        """
        # 1) click the Nth sector's link
        sector_link = self.wait.until(
            EC.element_to_be_clickable((By.XPATH,
                f"({SectorsLocators.SEC_FIRST_CARD[1]})[{sector_index+1}]"
            ))
        )
        self.driver.execute_script("arguments[0].scrollIntoView({block:'center'}); arguments[0].click();", sector_link)

        # 2) click the Mth dataset card
        dataset_card = self.wait.until(
            EC.element_to_be_clickable((By.XPATH,
                f"({SectorsLocators.SEC_DATASET_FIRST_CARD[1]})[{dataset_index+1}]"
            ))
        )
        self.driver.execute_script("arguments[0].scrollIntoView({block:'center'}); arguments[0].click();", dataset_card)

        # 3) find & wait for the Download link
        download_link = self.wait.until(
            EC.element_to_be_clickable(SectorsLocators.DOWNLOAD_LINK)
        )
        href = download_link.get_attribute("href")

        # 4) assert the href is non‐empty
        assert href, "Download link has no href attribute"

        # 5) HEAD the URL
        status = download_status(href)

        # 6) assert we got 2xx back
        assert 200 <= status < 300, f"Download HEAD returned HTTP {status}"

        return href, status

