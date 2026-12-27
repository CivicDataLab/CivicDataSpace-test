# locators/consumer/sector_detail_locators.py
#
# /sectors listing cards and the /sectors/<slug> page they open.

from selenium.webdriver.common.by import By


class SectorDetailLocators:
    BODY = (By.TAG_NAME, "body")
    SECTOR_CARDS = (By.XPATH, "//main//a[contains(@href,'/sectors/')]")
    SECTOR_CARD = "//main//a[contains(@href,'/sectors/{slug}?') or substring-after(@href,'/sectors/')='{slug}']"
    DATASET_LINKS = (By.XPATH, "//main//a[contains(@href,'/datasets/')]")
    SEARCH_INPUT = (By.XPATH, "//main//input[@type='text']")
    SORT_TRIGGER = (By.XPATH, "//main//button[@role='combobox']")
    SORT_OPTION = "//*[@role='option'][normalize-space()='{label}']"
