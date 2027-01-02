# locators/provider/review_locators.py
#
# Submit for review / Approve & publish (DataSpaceFrontend provider-flow/review/PublishControl),
# which stands where the Publish button stood on every publish step.

from selenium.webdriver.common.by import By


class ReviewLocators:
    # The control's buttons and the page's own Publish / Unpublish, by exact label.
    BUTTON = "//button[normalize-space()='{label}']"
    # Whatever could publish or unpublish: "Publish", "Publish Dataset", "Published", "Unpublish".
    PUBLISH_BUTTONS = (By.XPATH, "//button[normalize-space()='Publish' or starts-with(normalize-space(),'Publish ') or starts-with(normalize-space(),'Unpublish')]")
    # The innermost element holding the sentence: React splits "This {noun} is ..." into several text nodes.
    TEXT = "//main//*[contains(normalize-space(.),\"{text}\") and not(.//*[contains(normalize-space(.),\"{text}\")])]"
    TOAST = "//*[normalize-space(text())='{text}']"
    SEND_BACK_NOTE = (By.XPATH, "//div[@role='dialog']//textarea[@name='reviewNote']")
    SEND_BACK_CONFIRM = (By.XPATH, "//div[@role='dialog']//button[normalize-space()='Send back']")
    # The organisation sidebar, and a row of its Reviews page (the item is a link there).
    NAV_LINK = "//a[contains(@href,'/dashboard/organization/') and substring(@href, string-length(@href) - string-length('/{section}') + 1)='/{section}']"
    REVIEW_ROW = "//main//table//tbody/tr[.//a[@title='{title}']]"
    # Any dialog that asks for a note: one text box, one submit button.
    DIALOG_NOTE = (By.XPATH, "//div[@role='dialog']//textarea")
    DIALOG_SUBMIT = (By.XPATH, "//div[@role='dialog']//button[@type='submit']")
