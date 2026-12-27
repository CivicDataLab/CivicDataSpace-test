# tests/api/smoke/test_api_196_unknown_public_slug_is_404.py
#
# A public detail URL with a slug that matches nothing answers 404, as unknown datasets,
# use cases, collaboratives, AI models and publications do (test_con_func_308). Checked
# 2026-12-28 on dev and prod: events answer 404, but unknown sectors and publishers
# answer 200 with a "could not be found" page (a soft 404 that search engines index),
# and the sector one is titled "undefined | Sector Data". No card yet; the failing
# cases are in known_failures.txt. Not readonly: they fail on prod too.

import pytest

pytestmark = [pytest.mark.api, pytest.mark.smoke, pytest.mark.regression]

SLUG = "zz-auto-no-such-record"


@pytest.mark.parametrize("path", ["events", "sectors", "publishers", "publishers/organization"])
def test_api_196a_unknown_slug_is_404(dev_frontend_client, path):
    resp = dev_frontend_client.get(f"/{path}/{SLUG}", allow_redirects=False)
    assert resp.status_code == 404, f"/{path}/{SLUG} answered {resp.status_code}"


def test_api_196b_unknown_sector_title_is_not_undefined(dev_frontend_client):
    resp = dev_frontend_client.get(f"/sectors/{SLUG}")
    title = resp.text.partition("<title>")[2].partition("</title>")[0]
    assert title and "undefined" not in title, f"/sectors/{SLUG} is titled {title!r}"
