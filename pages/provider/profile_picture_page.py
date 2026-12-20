# pages/provider/profile_picture_page.py
#
# The picture (user) or logo (organization) row on the profile page: Replace, Remove,
# the saved image and the "isn't available yet" toast.

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC

from pages.provider.update_profile_page import UpdateProfilePage

ROW = '//input[@id="{id}"]/../..'


class ProfilePictureFieldPage(UpdateProfilePage):
    UNAVAILABLE_TOAST = (By.XPATH, '//*[text()[contains(., "available yet")]]')

    def __init__(self, driver, field_id):
        super().__init__(driver)
        self.field_id = field_id

    def _row(self, suffix=""):
        return (By.XPATH, ROW.format(id=self.field_id) + suffix)

    def saved_src(self):
        """The stored image's URL, or None when the row shows no (non-blob) image."""
        found = [e for e in self.driver.find_elements(*self._row("//img")) if not (e.get_attribute("src") or "").startswith("blob:")]
        return found[0].get_attribute("src") if found else None

    def wait_for_saved_image(self):
        self.wait_with_timeout(30).until(lambda d: self.saved_src(), message=f"{self.field_id}: no saved image shown")
        return self.saved_src()

    def pick(self, path):
        el = self.driver.find_element(By.ID, self.field_id)
        self.driver.execute_script("arguments[0].removeAttribute('style');", el)
        el.send_keys(path)
        return self

    def pick_once_loaded(self, path, tries=3, settle=2):
        """Pick `path` and keep it: the form resets from the saved profile when that loads,
        which drops a file picked before it. Re-pick until the preview survives `settle`s."""
        import time
        for _ in range(tries):
            self.pick(path)
            time.sleep(settle)
            if self.has_preview():
                return self
        raise AssertionError(f"{self.field_id}: the picked file's preview kept disappearing")

    def has_preview(self):
        return bool(self.driver.find_elements(*self._row('//img[starts-with(@src, "blob:")]')))

    def click_remove(self):
        self.wait_with_timeout(10).until(EC.element_to_be_clickable(self._row('//button[normalize-space()="Remove"]'))).click()
        return self

    def unavailable_toast_shown(self, timeout=3):
        try:
            self.wait_with_timeout(timeout).until(EC.visibility_of_element_located(self.UNAVAILABLE_TOAST))
            return True
        except Exception:
            return False
