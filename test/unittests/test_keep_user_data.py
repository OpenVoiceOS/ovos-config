"""No write of ovos-config may lose what the user wrote in the config file."""
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile
from os.path import exists, join
from unittest import TestCase

# The import of ovos_config builds the Configuration singleton from the environment, so it is
# never at the top of this file, and the commands run in a process of their own.
_RUN_CLI = """
import sys
from ovos_config.__main__ import config
sys.exit(config.main(sys.argv[1:], standalone_mode=False))
"""
# the comma after "en-US" is missing
BROKEN = '{\n  // my settings\n  "lang": "en-US"\n  "tts": {"module": "my-tts"}\n}\n'


class _TempConfig(TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix="ovos-config-keep-user-")
        self.addCleanup(shutil.rmtree, self.test_dir, ignore_errors=True)
        os.makedirs(join(self.test_dir, "mycroft"))
        self.user_conf = join(self.test_dir, "mycroft", "mycroft.conf")

    def write(self, text):
        with open(self.user_conf, "w") as f:
            f.write(text)

    def read(self):
        with open(self.user_conf) as f:
            return f.read()

    def run_cli(self, *args):
        return subprocess.run([sys.executable, "-c", _RUN_CLI, *args],
                              env={**os.environ, "XDG_CONFIG_HOME": self.test_dir},
                              capture_output=True, text=True, timeout=60)


class TestStoreOverAnInvalidFile(_TempConfig):
    def copies(self):
        return glob.glob(join(self.test_dir, "mycroft", "*.invalid"))

    def test_store_keeps_a_copy(self):
        from ovos_config.models import LocalConf
        self.write(BROKEN)
        conf = LocalConf(self.user_conf)
        conf["lang"] = "pt-PT"
        conf.store()

        self.assertEqual(json.loads(self.read()), {"lang": "pt-PT"})
        copies = self.copies()
        self.assertEqual(len(copies), 1)
        with open(copies[0]) as f:
            self.assertEqual(f.read(), BROKEN)

    def test_a_file_that_breaks_after_the_load_is_kept_too(self):
        from ovos_config.models import LocalConf
        self.write('{"lang": "en-US"}')
        conf = LocalConf(self.user_conf)
        self.write(BROKEN)
        conf.store()
        self.assertEqual(len(self.copies()), 1)

    def test_a_file_that_is_repaired_after_the_load_keeps_its_settings(self):
        from ovos_config.models import LocalConf
        self.write(BROKEN)
        conf = LocalConf(self.user_conf)
        conf["lang"] = "pt-PT"
        self.write('{"lang": "en-US", "tts": {"module": "my-tts"}}')
        conf.store()

        self.assertEqual(json.loads(self.read()), {"lang": "pt-PT", "tts": {"module": "my-tts"}})
        self.assertEqual(dict(conf), {"lang": "pt-PT", "tts": {"module": "my-tts"}})

    def test_yaml(self):
        from ovos_config.models import LocalConf
        path = join(self.test_dir, "mycroft", "mycroft.yaml")
        with open(path, "w") as f:
            f.write("lang: [en-US\ntts: x\n")
        LocalConf(path).store()
        self.assertEqual(len(self.copies()), 1)

    def test_no_copy_of_a_valid_or_an_empty_file(self):
        from ovos_config.models import LocalConf
        for text in ('{"lang": "en-US"}', "// comment\n{}", "// comment\n# comment\n", "\n", ""):
            with self.subTest(text=text):
                self.write(text)
                LocalConf(self.user_conf).store()
                self.assertEqual(self.copies(), [])


class TestCliRefusesAnInvalidFile(_TempConfig):
    COMMANDS = (("set", "-k", "/system_unit", "-v", "imperial"), ("telemetry", "--enable"),
                ("autoconfigure", "--lang", "pt-PT", "--online", "--male"))

    def test_nothing_is_written(self):
        for args in self.COMMANDS:
            with self.subTest(command=args[0]):
                self.write(BROKEN)
                result = self.run_cli(*args)
                self.assertEqual(self.read(), BROKEN)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("is not valid", result.stderr)

    def test_a_file_without_content_is_empty(self):
        for args, key in zip(self.COMMANDS, ("system_unit", "open_data", "stt")):
            for text in ("// my settings\n# nothing yet\n", "\n"):
                with self.subTest(command=args[0], text=text):
                    self.write(text)
                    result = self.run_cli(*args)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn(key, json.loads(self.read()))

    def test_an_empty_or_a_missing_file_is_no_error(self):
        self.write("")
        self.assertEqual(self.run_cli("telemetry", "--enable").returncode, 0)
        os.remove(self.user_conf)
        self.assertEqual(self.run_cli("telemetry", "--enable").returncode, 0)
        self.assertTrue(exists(self.user_conf))


class TestAutoconfigureKeepsWhatItSkips(_TempConfig):
    USER = {"tts": {"module": "my-tts", "my-tts": {"voice": "x"}},
            "stt": {"module": "my-stt", "my-stt": {"model": "y"}}}

    def setUp(self):
        super().setUp()
        self.write(json.dumps(self.USER))

    def test_tts_without_a_voice_option(self):
        result = self.run_cli("autoconfigure", "--lang", "pt-PT", "--online")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Skipping TTS configuration", result.stdout)
        self.assertEqual(json.loads(self.read())["tts"], self.USER["tts"])

    def test_sections_with_no_recommendation_for_the_language(self):
        # no STT or TTS file is close to Toki Pona
        result = self.run_cli("autoconfigure", "--lang", "tok", "--online", "--male")
        self.assertEqual(result.returncode, 0, result.stderr)
        for folder in ("online_stt", "online_male"):
            self.assertIn(f"{folder} not available", result.stdout)
        saved = json.loads(self.read())
        self.assertEqual(saved["tts"], self.USER["tts"])
        self.assertEqual(saved["stt"], self.USER["stt"])

    def test_a_section_with_a_recommendation_is_replaced(self):
        result = self.run_cli("autoconfigure", "--lang", "pt-PT", "--offline", "--male")
        self.assertEqual(result.returncode, 0, result.stderr)
        saved = json.loads(self.read())
        for section, module in (("tts", "my-tts"), ("stt", "my-stt")):
            self.assertNotEqual(saved[section]["module"], module)
            self.assertNotIn(module, saved[section])


class TestSetOnAList(_TempConfig):
    def test_the_default_entries_stay(self):
        with open(join(os.path.dirname(__file__), "..", "..", "ovos_config", "mycroft.conf")) as f:
            self.assertIn('"skill-ovos-stop.openvoiceos"', f.read())
        self.write("{}")
        result = self.run_cli("set", "-k", "blacklisted_skills", "-v", "myskill")
        self.assertEqual(result.returncode, 0, result.stderr)
        saved = json.loads(self.read())["skills"]["blacklisted_skills"]
        self.assertIn("skill-ovos-stop.openvoiceos", saved)
        self.assertEqual(saved[-1], "myskill")

    def test_the_list_of_the_user_grows_by_one(self):
        self.write('{"skills": {"blacklisted_skills": ["mine"]}}')
        self.run_cli("set", "-k", "blacklisted_skills", "-v", "myskill")
        self.assertEqual(json.loads(self.read())["skills"]["blacklisted_skills"], ["mine", "myskill"])
