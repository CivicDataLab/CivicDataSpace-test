# pages/provider/route_l_routes_page.py
#
# Opens a signed-in dashboard route by URL and reads what it shows.

from pages.base_page import BasePage


class RouteLPage(BasePage):
    def open(self, url: str, *needles: str, timeout: int = 45) -> str:
        """Load `url`, wait until the page text holds every needle, and return that text."""
        self.driver.get(url)
        seen = {}

        def shown(d):
            seen["url"] = d.current_url
            seen["text"] = d.find_element("tag name", "body").text
            return all(n in seen["text"] for n in needles)

        try:
            self.wait_with_timeout(timeout).until(shown)
        except Exception:
            missing = [n for n in needles if n not in seen.get("text", "")]
            raise AssertionError(
                f"{url} (ended on {seen.get('url')}) never showed {missing}; page text: {seen.get('text', '')[-600:]!r}"
            ) from None
        return seen["text"]

    def value_of(self, name: str, tag: str = "input") -> str:
        """The value of the form control called `name` (its name attribute)."""
        return self.wait_with_timeout(20).until(
            lambda d: d.find_element("css selector", f"{tag}[name='{name}']")
        ).get_attribute("value")

    def values_of_inputs(self) -> list[str]:
        return [e.get_attribute("value") for e in self.driver.find_elements("css selector", "main input, main textarea")]

    def wait_for_value(self, name: str, expected: str, tag: str = "input"):
        """Wait for a field to be filled from the saved record, then return it."""
        try:
            self.wait_with_timeout(30).until(lambda d: self.value_of(name, tag) == expected)
        except Exception:
            raise AssertionError(
                f"{self.driver.current_url}: field {name} holds {self.value_of(name, tag)!r}, expected {expected!r}"
            ) from None
        return expected

    def settle(self, url: str, *markers: str, timeout: int = 25) -> str:
        """Load `url` and return its text once any marker shows (case ignored), or when `timeout` runs out."""
        self.driver.get(url)
        text = lambda: self.driver.find_element("tag name", "body").text
        try:
            self.wait_with_timeout(timeout).until(lambda d: any(m.lower() in text().lower() for m in markers))
        except Exception:
            pass
        return text()
