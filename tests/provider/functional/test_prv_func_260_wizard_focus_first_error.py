# tests/provider/functional/test_prv_func_260_wizard_focus_first_error.py
#
# DataSpaceFrontend#583: when Continue fails, the wizard now puts keyboard focus in
# the field of the first error, so keyboard and screen reader users land on it.
# Before, only the use case wizard did this. The use case step is the control.
# Continue is pressed once the step's form has replaced its loading skeleton.
# Drafts come from the API ('zz-auto-' name); the `cleanup` fixture deletes them.

import pytest

from tests.provider.smoke.test_prv_021_wizard_validation import MESSAGES, _new_draft, _open_step

pytestmark = [pytest.mark.functional, pytest.mark.spread]

# (kind, step, a combobox label the step's form renders)
STEPS = [("dataset", "metadata", "Sector"), ("collaborative", "about", "Sector"),
         ("aimodel", "details", "Sector"), ("usecase", "connect", "SDG")]


def _failed_continue(kind, step, label, driver, base_url, provider_dashboard, provider_api, cleanup):
    page = _open_step(kind, step, _new_draft(kind, provider_api, cleanup), driver, base_url, provider_dashboard)
    page.wait_for_field(label)
    if kind != "usecase":  # the first error is the description, which can take focus only once its editor has loaded
        page.wait_for_rich_text_editor()
    return page.press_continue(MESSAGES[(kind, step)][0])


@pytest.mark.parametrize("kind,step,label", STEPS, ids=lambda v: v)
def test_prv_func_260a_failed_continue_focuses_the_first_error(kind, step, label, driver, base_url,
                                                               provider_dashboard, provider_api, cleanup):
    page = _failed_continue(kind, step, label, driver, base_url, provider_dashboard, provider_api, cleanup)
    state = page.first_error_focus()
    assert state.get("focused"), f"{kind}/{step}: focus is on {state.get('active')!r}, not the field of {state.get('error')!r}"


@pytest.mark.parametrize("kind,step,label", STEPS[:1], ids=lambda v: v)
def test_prv_func_260b_second_failed_continue_focuses_the_first_error(kind, step, label, driver, base_url,
                                                                      provider_dashboard, provider_api, cleanup):
    """The usual flow: fix nothing (or the wrong field) and press Continue again."""
    page = _failed_continue(kind, step, label, driver, base_url, provider_dashboard, provider_api, cleanup)
    page.press_continue(MESSAGES[(kind, step)][0])
    state = page.first_error_focus()
    assert state.get("focused"), (f"{kind}/{step}, second Continue: focus is on {state.get('active')!r}, "
                                  f"not the field of {state.get('error')!r}")
