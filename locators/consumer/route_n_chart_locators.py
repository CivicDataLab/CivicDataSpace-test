# locators/consumer/route_n_chart_locators.py
#
# The public /chart demo page: three ECharts (SVG) and one Leaflet map.

from selenium.webdriver.common.by import By


class RouteNChartLocators:
    CHARTS = (By.CSS_SELECTOR, "main [_echarts_instance_]")
    CHART_TEXT = (By.CSS_SELECTOR, "main [_echarts_instance_] svg text")
    MAP = (By.CSS_SELECTOR, "main .leaflet-container")
    MAP_REGIONS = (By.CSS_SELECTOR, "main .leaflet-container path")
    SHARE_BUTTONS = (By.XPATH, "//main//button[normalize-space()='Share']")
