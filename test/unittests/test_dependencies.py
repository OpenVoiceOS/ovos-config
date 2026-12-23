"""The runtime requirements leave the choice of a version to the resolver."""
import re
from pathlib import Path

import pytest
from packaging.requirements import Requirement

PYPROJECT = Path(__file__).parents[2] / "pyproject.toml"


def _requirement(name):
    # tomllib is not in Python 3.9
    line = re.search(rf'^\s*"({name}\b[^"]*)"', PYPROJECT.read_text(encoding="utf-8"), re.M)
    return Requirement(line.group(1))


@pytest.mark.parametrize("version", ["2.1", "2.6.0", "2.8.2", "2.9.0.post0", "3.0.0", "4.0.0"])
def test_dateutil_versions_with_gettz_are_allowed(version):
    assert version in _requirement("python-dateutil").specifier
