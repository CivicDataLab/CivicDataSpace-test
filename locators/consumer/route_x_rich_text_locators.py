# locators/consumer/route_x_rich_text_locators.py
from selenium.webdriver.common.by import By

RICH = "//div[contains(concat(' ', normalize-space(@class), ' '), ' rich-text-content ')]//div[contains(concat(' ', normalize-space(@class), ' '), ' ql-editor ')]"


class RichTextLocators:
    COLLABORATIVE_ABOUT = (By.XPATH, "//main//section[.//h2[@id='about-heading']]" + RICH)
    DATASET_ABOUT = (By.XPATH, "//div[@id='dataset-tab-panel-metadata']//h3[normalize-space()='About this dataset']/following-sibling::div" + RICH)
    AIMODEL_ABOUT = (By.XPATH, "//main" + RICH)
