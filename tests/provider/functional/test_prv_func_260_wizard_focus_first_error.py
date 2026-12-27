# tests/provider/functional/test_prv_func_260_wizard_focus_first_error.py
#
# DataSpaceFrontend#583: when Continue fails, the wizard now puts keyboard focus in
# the field of the first error, so keyboard and screen reader users land on it.
# Before, only the use case wizard did this. The use case step is the control.
# Continue is pressed from the keyboard, the user this is for (see press_continue_with_keyboard).
# Drafts come from the API ('zz-auto-' name); the `cleanup` fixture deletes them.

import pytest

from tests.provider.smoke.test_prv_021_wizard_validation import MESSAGES, _new_draft, _open_step

pytestmark = [pytest.mark.functional, pytest.mark.spread]


@pytest.mark.parametrize("kind,step", [("dataset", "metadata"), ("collaborative", "about"),
                                       ("aimodel", "details"), ("usecase", "connect")], ids=lambda v: v)
def test_prv_func_260_failed_continue_focuses_the_first_error(kind, step, driver, base_url, provider_dashboard,
                                                              provider_api, cleanup):
    page = _open_step(kind, step, _new_draft(kind, provider_api, cleanup), driver, base_url, provider_dashboard)
    page.press_continue_with_keyboard(MESSAGES[(kind, step)][0])
    state = page.first_error_focus()
    assert state.get("focused"), f"{kind}/{step}: focus is on {state.get('active')!r}, not the field of {state.get('error')!r}"
