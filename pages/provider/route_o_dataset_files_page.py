# pages/provider/route_o_dataset_files_page.py

import platform

from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC

from locators.provider.route_o_locators import RouteODatasetFileLocators as L
from pages.base_page import BasePage


class DatasetFilesPage(BasePage):
    """Dataset editor Resources step: rename a data file (delete is CreateDatasetPage.delete_file)."""

    def names(self) -> list[str]:
        return [e.text.strip() for e in self.driver.find_elements(By.XPATH, L.NAMES)]

    def wait_for_name(self, name: str):
        self.wait_with_timeout(60).until(lambda d: name in self.names(), message=f"{name!r} is not listed; the list reads {self.names()}")
        return self

    def rename(self, name: str, new_name: str):
        self.click_until((By.XPATH, L.RENAME.format(name=name)), EC.visibility_of_element_located((By.XPATH, L.NAME_INPUT.format(name=name))),
                         message=f"Rename on {name!r} never opened the name field")
        box = self.find((By.XPATH, L.NAME_INPUT.format(name=name)))
        # Not both: on Linux, Cmd+A types an "a" into the name.
        box.send_keys(Keys.COMMAND if platform.system() == "Darwin" else Keys.CONTROL, "a")
        box.send_keys(new_name, Keys.ENTER)
        try:
            self.wait_with_timeout(30).until(lambda d: new_name in self.names())
        except TimeoutException:
            raise TimeoutException(f"The card never read {new_name!r}; it reads {self.names()}") from None
        return self
