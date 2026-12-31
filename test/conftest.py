"""Keep the test run away from the configuration of the user.

ovos_config reads HOME and XDG_CONFIG_HOME once, at import, and saves to the
path that it found then. The scratch folders must be in place before the
first test module imports it. HOME is one of them, because some tests unset
XDG_CONFIG_HOME.
"""
import atexit
import os
import shutil
import sys
import tempfile

if "ovos_config" in sys.modules:
    raise RuntimeError("a pytest plugin imported ovos_config before test/conftest.py, so the tests "
                       "would write the real user config: disable it (for ovoscope: -p no:ovoscope)")

_home = tempfile.mkdtemp(prefix="ovos-config-test-home-")
atexit.register(shutil.rmtree, _home, ignore_errors=True)
os.environ["HOME"] = _home
for _var, _folder in (("XDG_CONFIG_HOME", ".config"),
                      ("XDG_DATA_HOME", ".local/share"),
                      ("XDG_STATE_HOME", ".local/state"),
                      ("XDG_CACHE_HOME", ".cache")):
    os.environ[_var] = os.path.join(_home, _folder)
