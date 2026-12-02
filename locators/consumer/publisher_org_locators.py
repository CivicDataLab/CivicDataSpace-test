# locators/consumer/publisher_org_locators.py
#
# /publishers listing cards and the /publishers/organization/<name>_<id> page they open.

from selenium.webdriver.common.by import By


class PublisherOrgLocators:
    BODY = (By.TAG_NAME, "body")
    ORG_CARDS = (By.XPATH, "//main//a[contains(@href,'/publishers/organization/')]")
    DATASETS_TAB = (By.XPATH, "//main//*[@role='tab' or self::button][normalize-space()='Datasets']")
    DATASET_LINKS = (By.XPATH, "//main//a[contains(@href,'/datasets/')]")
    # Header facts read "12 Datasets", "1 Use Case", "2 Sectors".
    COUNT_LINE = r"^(\d+) (Use Cases?|Datasets?|Sectors?)$"
