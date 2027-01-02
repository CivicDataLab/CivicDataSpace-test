# pages/provider/activity_page.py
#
# The organisation's Activity page. Actions only; the tests assert. Rows, search
# and empty states are the shared table's (ListingTablePage).

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC

from locators.provider.activity_locators import ActivityLocators as L
from locators.provider.listing_table_locators import ListingTableLocators
from pages.provider.listing_table_page import ListingTablePage


class ActivityPage(ListingTablePage):
    def open(self, base_url: str, org_slug: str, query: str = "") -> "ActivityPage":
        self.driver.get(f"{base_url.rstrip('/')}/dashboard/organization/{org_slug}/activity{query}")
        return self

    def wait_for_download_button(self):
        return self.wait_with_timeout(45).until(EC.element_to_be_clickable(L.DOWNLOAD),
                                                message=f"No 'Download CSV' button on {self.driver.current_url}")

    def open_all_members(self) -> "ActivityPage":
        self.wait_with_timeout(45).until(EC.element_to_be_clickable(L.ALL_TAB), message="No 'All members' tab")
        self.click_until(L.ALL_TAB, lambda d: "view=all" in d.current_url, message="'All members' never opened")
        return self

    def open_member(self, member_id: str, name: str) -> "ActivityPage":
        self.wait_with_timeout(45).until(EC.element_to_be_clickable(ListingTableLocators.SEARCH_INPUT),
                                         message="The members table never showed its search box")
        self.search(name)
        link = (By.XPATH, L.MEMBER_LINK.format(member_id=member_id))
        self.wait_with_timeout(30).until(EC.element_to_be_clickable(link), message=f"No member row for {name!r}")
        self.click_until(link, EC.visibility_of_element_located(L.BACK), message=f"{name!r}'s log never opened")
        return self

    def headers(self) -> list[str]:
        return [h.text.strip() for h in self.driver.find_elements(*L.HEADERS)]

    def filter_by(self, what: str, option: str) -> "ActivityPage":
        """Tick `option` in the 'Any action' / 'Any type' select of the Filter popover and apply it."""
        select = (By.XPATH, L.FILTER_SELECT.format(what=what))
        choice = (By.XPATH, L.FILTER_OPTION.format(option=option))
        self.click_until(L.FILTER, EC.visibility_of_element_located(select), message="'Filter' never opened")
        self.click_until(select, EC.visibility_of_element_located(choice), message=f"'Any {what}' never opened")
        self.js_click(choice)
        self.js_click(L.FILTER_APPLY)
        return self

    def filter_dates(self, start: str, end: str) -> "ActivityPage":
        """Set the Filter popover's From and To (ISO dates) and apply."""
        self.click_until(L.FILTER, EC.visibility_of_element_located(L.DATE_FROM), message="'Filter' never opened")
        for field, value in ((L.DATE_FROM, start), (L.DATE_TO, end)):
            # Typing into a date input depends on the browser's locale; set the value as React reads it.
            self.driver.execute_script(
                "Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(arguments[0], arguments[1]);"
                "arguments[0].dispatchEvent(new Event('input', {bubbles: true}));", self.find(field), value)
        self.js_click(L.FILTER_APPLY)
        return self

    def today(self, offset: int = 0) -> str:
        """The browser's own date, `offset` days on: the page sends its timezone with the filter."""
        return self.driver.execute_script(
            "const d = new Date(); d.setDate(d.getDate() + arguments[0]); return d.toLocaleDateString('en-CA');", offset)

    def wait_for_no_match(self) -> None:
        self.wait_with_timeout(30).until(lambda d: any(
            e.text.strip() == L.NO_MATCH for e in d.find_elements(*ListingTableLocators.EMPTY_CELL)),
            message="The table never said no record matches the filter")

    def download_csv(self) -> str:
        """Press 'Download CSV' and return the text of the file the page builds."""
        self.driver.execute_script(
            "window.__csv = null; const make = URL.createObjectURL.bind(URL);"
            "URL.createObjectURL = (blob) => { blob.text().then((t) => { window.__csv = t; }); return make(blob); };")
        self.wait_for_download_button()
        self.js_click(L.DOWNLOAD)
        return self.wait_with_timeout(30).until(lambda d: d.execute_script("return window.__csv"),
                                                message="'Download CSV' built no file")

    def sideways_overflow(self) -> int:
        """Pixels the page, or anything around the table, can be scrolled sideways.
        The table's own scroll container is meant to scroll on a phone."""
        # The dashboard's column scrolls by itself, so the document alone would never show an overflow.
        return self.driver.execute_script(
            "let most = document.documentElement.scrollWidth - document.documentElement.clientWidth;"
            "for (let el = document.querySelector('main table'); el; el = el.parentElement)"
            "  if (!String(el.className).includes('DataTable') && ['auto', 'scroll'].includes(getComputedStyle(el).overflowX))"
            "    most = Math.max(most, el.scrollWidth - el.clientWidth);"
            "return most;")

    def past_the_edge(self) -> list:
        """The elements that reach past the right edge, to name what overflowed."""
        return self.driver.execute_script(
            "const edge = document.documentElement.clientWidth;"
            "return [...document.querySelectorAll('body *')]"
            "  .filter(e => e.getBoundingClientRect().right > edge + 1 && !e.closest('[class*=ScrollContainer]'))"
            "  .slice(0, 8).map(e => e.tagName + '.' + String(e.className).slice(0, 60)"
            "    + ' right=' + Math.round(e.getBoundingClientRect().right) + '/' + edge);")
