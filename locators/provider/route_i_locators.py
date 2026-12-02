# locators/provider/route_i_locators.py

import re

from selenium.webdriver.common.by import By


class RouteILocators:
    OWN_DASHBOARD = re.compile(r"/dashboard/self/[^/?#]+")
    MAIN = (By.TAG_NAME, "main")
    # A labelled input (the label's `for` names it).
    FIELD = "//input[@id=//label[normalize-space()='{label}']/@for] | //textarea[@id=//label[normalize-space()='{label}']/@for]"
    # What the 404 page and the app's error boundary say.
    ERROR_TEXT = ("Page not found", "This page could not be found", "Something went wrong", "Application error")
