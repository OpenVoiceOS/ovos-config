"""How `ovos-config get` and `set` find a key, and what `set` writes over a null."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from os.path import join
from unittest import TestCase

# in a process of its own, as in test_cli.py: the import builds the Configuration singleton
_RUN_CLI = """
import sys
from ovos_config.__main__ import config
sys.exit(config.main(sys.argv[1:], standalone_mode=False))
"""


class _Cli(TestCase):
    USER = {"tts": {"module": "one", "fallback_module": "two"}, "zz_empty": {"value": None}}

    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix="ovos-config-cli-keys-")
        self.addCleanup(shutil.rmtree, self.test_dir, ignore_errors=True)
        os.makedirs(join(self.test_dir, "mycroft"))
        self.user_conf = join(self.test_dir, "mycroft", "mycroft.conf")
        with open(self.user_conf, "w") as f:
            json.dump(self.USER, f)

    def run_cli(self, *args):
        result = subprocess.run([sys.executable, "-c", _RUN_CLI, *args],
                                env={**os.environ, "XDG_CONFIG_HOME": self.test_dir, "COLUMNS": "200"},
                                stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def saved(self):
        with open(self.user_conf) as f:
            return json.load(f)


class TestStrictPath(_Cli):
    def test_get_finds_the_one_key(self):
        self.assertEqual(self.run_cli("get", "-k", "/tts/module").strip(), "Value: one, found in /tts/module")

    def test_the_case_of_the_letters_does_not_matter(self):
        self.assertIn("found in /tts/module", self.run_cli("get", "-k", "/TTS/Module"))

    def test_a_part_of_a_key_is_no_match(self):
        self.assertIn("No key", self.run_cli("get", "-k", "/tts/modul"))

    def test_a_search_without_the_slash_stays_loose(self):
        out = self.run_cli("get", "-k", "tts/modul")
        self.assertIn("/tts/module", out)
        self.assertIn("/tts/fallback_module", out)

    def test_set_writes_the_one_key_and_does_not_ask(self):
        self.run_cli("set", "-k", "/tts/module", "-v", "three")
        self.assertEqual(self.saved()["tts"], {"module": "three", "fallback_module": "two"})


class TestSetOverANull(_Cli):
    def test_the_value_is_written(self):
        for text, value in (("hello", "hello"), ("5", 5), ("0.5", 0.5), ("true", True), ('"5"', "5")):
            with self.subTest(text=text):
                self.setUp()
                self.run_cli("set", "-k", "/zz_empty/value", "-v", text)
                saved = self.saved()["zz_empty"]["value"]
                self.assertEqual(saved, value)
                self.assertIs(type(saved), type(value))
