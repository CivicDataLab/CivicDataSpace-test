# locators/provider/rich_text_image_locators.py

from selenium.webdriver.common.by import By


class RichTextImageLocators:
    """Image upload in the shared rich text editor (Quill), on a page with one editor."""

    TOOLBAR_IMAGE = (By.CSS_SELECTOR, ".rich-text-editor .ql-toolbar button.ql-image")
    FILE_INPUT = (By.CSS_SELECTOR, ".rich-text-editor input[type='file'][aria-label='Upload an image']")
    EMBEDDED_IMAGE = (By.CSS_SELECTOR, ".rich-text-editor .ql-editor img")
    NEXT_FIELD = (By.XPATH, "//label[contains(.,'External Link')]/following::input[1]")
