"""Every known_failures.txt entry must name a real test, or it silently stops covering it (an entry cut off at
`::test_` let ten failures turn the run red)."""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
pytestmark = [pytest.mark.api, pytest.mark.smoke]


def _entries():
    for line in (ROOT / "known_failures.txt").read_text().splitlines():
        entry = line.partition("#")[0].strip()
        if entry:
            yield entry


@pytest.mark.parametrize("entry", list(_entries()))
def test_api_117_known_failure_entry_names_a_real_test(entry):
    path, _, rest = entry.partition("::")
    file = ROOT / path
    assert file.is_file(), f"{entry}: {path} does not exist"
    if rest:
        name = rest.split("::")[-1].split("[")[0]
        assert re.search(rf"(def|class) {re.escape(name)}\b", file.read_text()), f"{entry}: no test or class named {name} in {path}"
