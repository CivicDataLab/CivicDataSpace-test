# locators/provider/route_k_locators.py
from selenium.webdriver.common.by import By


class RouteKLocators:
    BODY = (By.TAG_NAME, "body")
    MODEL_NAME_INPUT = (By.XPATH, "//input[@name='modelName']")
    CHART_NAME_INPUT = (By.XPATH, "//input[@name='reviewChartName']")
    IMAGE_PREVIEW = (By.XPATH, "//main//img")
    # Wording of the three ways a signed-in route can fail instead of rendering the editor.
    ERROR_MARKERS = ("This page could not be found", "Page not found", "Application error", "Something went wrong")
    LOGIN_URL_PARTS = ("/auth/", "/login", "keycloak", "openid-connect")
