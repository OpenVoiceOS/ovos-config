import os
import subprocess
import sys
import tempfile
from os.path import dirname, join
from unittest import TestCase

UNITTESTS = dirname(__file__)
USER_CONF = b'{"lang": "pt-PT", "mine": true}\n'


class TestUserConfigUntouched(TestCase):
    def test_a_run_leaves_the_config_of_the_user(self):
        # the first test imports ovos_config before the second one sets
        # XDG_CONFIG_HOME and saves the whole configuration
        nodes = [join(UNITTESTS, "test_locations.py") + "::TestLocations::test_get_config_dirs",
                 join(UNITTESTS, "test_configuration.py")
                 + "::TestConfiguration::test_config_patches_filewatch"]
        with tempfile.TemporaryDirectory() as home:
            conf = join(home, ".config", "mycroft", "mycroft.conf")
            os.makedirs(dirname(conf))
            with open(conf, "wb") as f:
                f.write(USER_CONF)
            env = {k: v for k, v in os.environ.items() if not k.startswith("XDG_")}
            env["HOME"] = home
            result = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                                     *nodes],
                                    cwd=dirname(dirname(UNITTESTS)), env=env,
                                    capture_output=True, text=True, timeout=120)
            # both tests ran: they pass or fail, but none is lost
            self.assertIn(result.returncode, (0, 1), result.stdout + result.stderr)
            with open(conf, "rb") as f:
                self.assertEqual(f.read(), USER_CONF)
