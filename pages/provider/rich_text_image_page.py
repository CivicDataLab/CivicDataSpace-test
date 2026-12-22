# pages/provider/rich_text_image_page.py

from selenium.webdriver.support import expected_conditions as EC

from locators.provider.rich_text_image_locators import RichTextImageLocators as L
from pages.base_page import BasePage


class RichTextImagePage(BasePage):
    """Uploading an image into a wizard's rich text description."""

    def upload(self, path):
        """Press the toolbar's image button and choose `path`, without the OS file dialog."""
        button = self.wait_with_timeout(30).until(EC.element_to_be_clickable(L.TOOLBAR_IMAGE))
        # The button's handler remembers which editor to insert into, then clicks the
        # hidden file input; that click is swallowed so no native dialog opens.
        file_input = self.driver.find_element(*L.FILE_INPUT)
        self.driver.execute_script(
            "arguments[0].addEventListener('click', e => e.preventDefault(), {once: true});"
            "arguments[1].scrollIntoView({block:'center'});", file_input, button)
        button.click()
        file_input.send_keys(str(path))
        return self

    def image_url(self, timeout=45):
        """`src` of the image in the editor once it has really loaded, else None."""
        def loaded(driver):
            return driver.execute_script(
                "const i = document.querySelector(arguments[0]);"
                "return i && i.complete && i.naturalWidth > 0 ? i.src : null;", L.EMBEDDED_IMAGE[1])
        try:
            return self.wait_with_timeout(timeout).until(loaded)
        except Exception:
            return None

    def leave_editor(self):
        """Click the next field, which saves the editor (a scripted blur() does not)."""
        field = self.driver.find_element(*L.NEXT_FIELD)
        self.driver.execute_script("arguments[0].scrollIntoView({block:'center'});", field)
        self.wait.until(EC.element_to_be_clickable(L.NEXT_FIELD)).click()
        return self
