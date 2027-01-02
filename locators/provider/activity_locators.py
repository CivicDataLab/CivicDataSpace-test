# locators/provider/activity_locators.py
#
# The organisation dashboard's Activity page (DataSpaceFrontend
# dashboard/organization/<slug>/activity). Its tables are the shared DataTable,
# so rows and the search box are ListingTableLocators'.

from selenium.webdriver.common.by import By


class ActivityLocators:
    ADMINS_ONLY = "Only organisation admins can see the activity log."
    ALL_TAB = (By.XPATH, "//main//button[@role='tab' and normalize-space()='All members']")
    MEMBER_LINK = ("//main//table//tbody//a[substring(@href, string-length(@href) - string-length('member={member_id}') + 1)"
                   "='member={member_id}']")
    BACK = (By.XPATH, "//main//a[normalize-space()='Back to all members']")
    HEADERS = (By.XPATH, "//main//table//thead//th")
    DOWNLOAD = (By.XPATH, "//main//button[normalize-space()='Download CSV']")
    # The filter popover and its option menu are portals, outside <main>.
    FILTER = (By.XPATH, "//main//button[normalize-space()='Filter']")
    FILTER_SELECT = "//button[normalize-space()='Any {what}']"
    FILTER_OPTION = "//*[@role='listbox']//button[@role='option' and normalize-space()='{option}']"
    # The date range's two inputs, "From" and "To".
    DATE_FROM = (By.NAME, "createdAt-min")
    DATE_TO = (By.NAME, "createdAt-max")
    NO_MATCH = "No records match your filters"
    FILTER_APPLY = (By.XPATH, "//button[normalize-space()='Apply']")
