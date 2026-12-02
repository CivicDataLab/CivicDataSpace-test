# locators/provider/route_s_locators.py
#
# Publication Files step: a block's description box and rename field.

from locators.provider.route_o_locators import RouteOLocators as O


class RouteSLocators:
    DESCRIPTION = O.BLOCK_ROW + "//*[@name='blockDescription']"
    RENAME = "//main//article[.//p[normalize-space()='{title}']]//button[normalize-space()='Rename']"
    NAME_INPUT = "//main//article[.//p[normalize-space()='{title}']]//input[@name='fileName']"
