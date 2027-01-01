# pages/provider/route_s_publication_file_page.py

import platform

from selenium.webdriver import Keys
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC

from locators.provider.route_s_locators import RouteSLocators as S
from pages.provider.route_o_publication_files_page import PublicationFilesPage


class PublicationFileEditPage(PublicationFilesPage):
    """Files step: describe and rename an item (actions only)."""

    def describe(self, title: str, text: str, leave: bool = True):
        box = self.wait.until(EC.element_to_be_clickable((By.XPATH, S.DESCRIPTION.format(title=title))))
        self.driver.execute_script("arguments[0].scrollIntoView({block:'center'});", box)
        box.click()
        box.send_keys(text)
        if leave:
            box.send_keys(Keys.TAB)
        return self

    def description_of(self, title: str) -> str:
        return self.find((By.XPATH, S.DESCRIPTION.format(title=title))).get_attribute("value")

    def rename(self, title: str, new_title: str):
        self.click_until((By.XPATH, S.RENAME.format(title=title)), EC.visibility_of_element_located((By.XPATH, S.NAME_INPUT.format(title=title))),
                         message=f"Rename on {title!r} never opened the name field")
        box = self.find((By.XPATH, S.NAME_INPUT.format(title=title)))
        # Not both: on Linux, Cmd+A types an "a" into the name.
        box.send_keys(Keys.COMMAND if platform.system() == "Darwin" else Keys.CONTROL, "a")
        box.send_keys(new_title, Keys.ENTER)
        self.wait_for_titles_containing(new_title)
        return self

    def wait_for_titles_containing(self, title: str):
        try:
            self.wait_with_timeout(30).until(lambda d: title in self.titles())
        except TimeoutException:
            raise TimeoutException(f"The Files list reads {self.titles()}, expected {title!r}") from None
        return self
