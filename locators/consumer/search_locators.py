# locators/consumer/search_locators.py
#
# The unified /search page and the home page search bar that leads to it.

from selenium.webdriver.common.by import By


class SearchLocators:
    HOME_SEARCH_BAR = (By.XPATH, "//input[@placeholder='Search for any data']")
    BODY = (By.TAG_NAME, "body")
    # Type tabs read "Datasets(338)"; tabs for types with no hits show no count.
    TAB_COUNT = r"^(All|Datasets|Use Cases|AI Models|Publications|Events|Collaboratives|Publishers)\((\d+)\)$"
    RESULT_LINKS = (By.XPATH, "//main//a[contains(@href,'/datasets/') or contains(@href,'/usecases/') or contains(@href,'/aimodels/') or contains(@href,'/publications/') or contains(@href,'/collaboratives/') or contains(@href,'/events/') or contains(@href,'/publishers/')]")
