import json
import os
import shutil
import subprocess
import sys
import tempfile
from os.path import join
from unittest import TestCase


# ovos_config.__main__ builds a Configuration() singleton (and a file
# watcher) at import time. Running the CLI in a subprocess with its own
# isolated XDG_CONFIG_HOME keeps that singleton out of the test process, so
# it can't race with other test modules that assume they're the first to
# import ovos_config (see test_configuration.py's setUpClass).
_RUN_CLI = """
import sys
from ovos_config.__main__ import config
sys.exit(config.main(sys.argv[1:], standalone_mode=False))
"""


class TestCliConfigTargets(TestCase):
    """Regression tests: CONFIGS used to be indexed by position, which
    silently swapped the Assistant and User configurations once the
    Assistant entry was inserted at index 2 of the list. `show --user` used
    to display the Assistant config, `show --assistant` used to display the
    User config, and `set` wrote every change to the Assistant config file
    instead of the User config file.
    """

    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix="ovos-config-cli-test-")
        self.addCleanup(shutil.rmtree, self.test_dir, ignore_errors=True)
        os.makedirs(join(self.test_dir, "mycroft"), exist_ok=True)
        self.user_conf = join(self.test_dir, "mycroft", "mycroft.conf")
        self.assistant_conf = join(self.test_dir, "mycroft", "runtime.conf")
        with open(self.user_conf, "w") as f:
            json.dump({"marker": "user"}, f)
        with open(self.assistant_conf, "w") as f:
            json.dump({"marker": "assistant"}, f)

    def _run(self, *args):
        env = dict(os.environ)
        env["XDG_CONFIG_HOME"] = self.test_dir
        return subprocess.run(
            [sys.executable, "-c", _RUN_CLI, *args],
            env=env, capture_output=True, text=True, timeout=30)

    def test_show_user_uses_user_config(self):
        result = self._run("show", "--user")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("marker", result.stdout)
        self.assertIn("user", result.stdout)
        self.assertNotIn("Configuration: Assistant", result.stdout)

    def test_show_assistant_uses_assistant_config(self):
        result = self._run("show", "--assistant")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("marker", result.stdout)
        self.assertIn("assistant", result.stdout)
        self.assertNotIn("Configuration: User", result.stdout)

    def test_set_writes_user_config_not_assistant(self):
        result = self._run("set", "-k", "marker", "-v", "touched")
        self.assertEqual(result.returncode, 0, result.stderr)

        with open(self.user_conf) as f:
            user_data = json.load(f)
        with open(self.assistant_conf) as f:
            assistant_data = json.load(f)

        self.assertEqual(user_data.get("marker"), "touched")
        self.assertEqual(assistant_data.get("marker"), "assistant")


class TestAutoconfigureOfflineVoices(TestCase):
    """Regression tests: grant-funded phoonnx voices exist for Asturian,
    Aragonese, Occitan and Frisian, but `autoconfigure` had no
    offline_male/offline_female recommendation file for them, so it printed
    "not available" instead of setting up the voice.
    """

    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix="ovos-config-cli-test-")
        self.addCleanup(shutil.rmtree, self.test_dir, ignore_errors=True)

    def _run(self, *args):
        env = dict(os.environ)
        env["XDG_CONFIG_HOME"] = self.test_dir
        return subprocess.run(
            [sys.executable, "-c", _RUN_CLI, *args],
            env=env, capture_output=True, text=True, timeout=30)
    def test_ast_es_male_voice_recommended(self):
        result = self._run("autoconfigure", "--lang", "ast-ES", "--offline", "--male")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("offline_male not available", result.stdout)
        self.assertIn("OpenVoiceOS/phoonnx_ast_miro_unicode", result.stdout)

    def test_an_es_female_voice_recommended(self):
        result = self._run("autoconfigure", "--lang", "an-ES", "--offline", "--female")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("offline_female not available", result.stdout)
        self.assertIn("OpenVoiceOS/phoonnx_an_dii_unicode", result.stdout)

    def test_oc_fr_male_voice_recommended(self):
        result = self._run("autoconfigure", "--lang", "oc-FR", "--offline", "--male")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("offline_male not available", result.stdout)
        self.assertIn("OpenVoiceOS/phoonnx_oc_miro_unicode", result.stdout)

    def test_fy_nl_female_voice_recommended(self):
        result = self._run("autoconfigure", "--lang", "fy-NL", "--offline", "--female")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("offline_female not available", result.stdout)
        self.assertIn("OpenVoiceOS/phoonnx_fy-NL_dii_unicode", result.stdout)

    def test_pt_pt_merges_the_portuguese_of_portugal_file(self):
        result = self._run("autoconfigure", "--lang", "pt-pt", "--offline", "--male")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(join("base", "pt-PT.conf"), result.stdout)
        self.assertNotIn("pt-BR.conf", result.stdout)

    def test_eu_es_merges_the_basque_file(self):
        result = self._run("autoconfigure", "--lang", "eu-ES", "--offline", "--male")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(join("base", "eus.conf"), result.stdout)

    def test_empty_lang_is_refused_before_anything_is_written(self):
        result = self._run("autoconfigure", "--lang", "", "--offline", "--male")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("--lang must not be empty", result.stderr + result.stdout)
        self.assertNotIn('"lang"', result.stdout)
        self.assertFalse(os.path.exists(join(self.test_dir, "mycroft", "mycroft.conf")))


class TestCliTelemetry(TestCase):
    """The open-data telemetry endpoint moved from metrics.tigregotico.pt
    (now dead) to metrics.openvoiceos.pt. `telemetry --enable` must append
    the live endpoint and, as a one-time migration, drop the dead one from
    any config that enabled it before the move."""

    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix="ovos-config-cli-telemetry-")
        self.addCleanup(shutil.rmtree, self.test_dir, ignore_errors=True)
        os.makedirs(join(self.test_dir, "mycroft"), exist_ok=True)
        self.user_conf = join(self.test_dir, "mycroft", "mycroft.conf")
        with open(self.user_conf, "w") as f:
            json.dump({}, f)
    def _run(self, *args):
        env = dict(os.environ)
        env["XDG_CONFIG_HOME"] = self.test_dir
        return subprocess.run(
            [sys.executable, "-c", _RUN_CLI, *args],
            env=env, capture_output=True, text=True, timeout=30)

    def test_enable_adds_new_endpoint(self):
        result = self._run("telemetry", "--enable")
        self.assertEqual(result.returncode, 0, result.stderr)
        with open(self.user_conf) as f:
            data = json.load(f)
        urls = data["open_data"]["intent_urls"]
        self.assertIn("https://metrics.openvoiceos.pt/intents", urls)
        self.assertNotIn("https://metrics.tigregotico.pt/intents", urls)

    def test_enable_migrates_dead_endpoint_away(self):
        with open(self.user_conf, "w") as f:
            json.dump({"open_data": {
                "intent_urls": ["https://metrics.tigregotico.pt/intents"]}},
                f)

        result = self._run("telemetry", "--enable")
        self.assertEqual(result.returncode, 0, result.stderr)
        with open(self.user_conf) as f:
            data = json.load(f)
        urls = data["open_data"]["intent_urls"]
        self.assertNotIn("https://metrics.tigregotico.pt/intents", urls)
        self.assertIn("https://metrics.openvoiceos.pt/intents", urls)

    def test_enable_removes_all_dead_endpoint_occurrences(self):
        """Regression test: remove(old_url) only drops the first occurrence.
        If the old URL appears twice, both must be removed."""
        with open(self.user_conf, "w") as f:
            json.dump({"open_data": {
                "intent_urls": [
                    "https://metrics.tigregotico.pt/intents",
                    "https://example.com/other",
                    "https://metrics.tigregotico.pt/intents"
                ]}},
                f)

        result = self._run("telemetry", "--enable")
        self.assertEqual(result.returncode, 0, result.stderr)
        with open(self.user_conf) as f:
            data = json.load(f)
        urls = data["open_data"]["intent_urls"]
        # Old URL should not appear at all
        self.assertEqual(urls.count("https://metrics.tigregotico.pt/intents"), 0,
                        "old_url should be completely removed, not just first occurrence")
        # Other URLs should be preserved
        self.assertIn("https://example.com/other", urls)
        # New endpoint should be added
        self.assertIn("https://metrics.openvoiceos.pt/intents", urls)


class TestAutoconfigureGpuPortuguese(TestCase):
    """The Portuguese GPU model has fp32 files only, and the offline tier
    that `--gpu` merges first sets `quantization` to int8."""

    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix="ovos-config-cli-test-")
        self.addCleanup(shutil.rmtree, self.test_dir, ignore_errors=True)

    def _stt(self, lang):
        env = dict(os.environ)
        env["XDG_CONFIG_HOME"] = self.test_dir
        result = subprocess.run(
            [sys.executable, "-c", _RUN_CLI, "autoconfigure", "--lang", lang, "--gpu"],
            env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        with open(join(self.test_dir, "mycroft", "mycroft.conf")) as f:
            return json.load(f)["stt"]["ovos-stt-plugin-onnx-asr"]

    def test_portuguese_gpu_model_loads_its_fp32_files(self):
        for lang in ("pt-BR", "pt-PT"):
            with self.subTest(lang=lang):
                self.assertEqual(self._stt(lang), {
                    "model": "OpenVoiceOS/whisper-large-v3-pt-onnx",
                    "quantization": None,
                    "use_cuda": True})

    def test_a_gpu_model_with_int8_files_keeps_int8(self):
        self.assertEqual(self._stt("en-US"), {
            "model": "nemo-canary-1b-v2",
            "quantization": "int8",
            "use_cuda": True})


class TestAutoconfigureBrowser(TestCase):
    """`--browser` merges the small speech-to-text models over the offline
    preset, for OVOS in a browser (Pyodide)."""

    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix="ovos-config-cli-test-")
        self.addCleanup(shutil.rmtree, self.test_dir, ignore_errors=True)

    def _run(self, *args):
        env = dict(os.environ)
        env["XDG_CONFIG_HOME"] = self.test_dir
        return subprocess.run(
            [sys.executable, "-c", _RUN_CLI, "autoconfigure", *args],
            env=env, capture_output=True, text=True, timeout=30)

    def _stt(self, lang):
        result = self._run("--lang", lang, "--browser")
        self.assertEqual(result.returncode, 0, result.stderr)
        with open(join(self.test_dir, "mycroft", "mycroft.conf")) as f:
            return json.load(f)["stt"]

    def test_a_browser_model_replaces_the_offline_one(self):
        stt = self._stt("da-DK")
        self.assertEqual(stt["module"], "ovos-stt-plugin-onnx-asr")
        self.assertEqual(stt["ovos-stt-plugin-onnx-asr"], {
            "model": "OpenVoiceOS/nvidia-parakeet-rnnt-110m-da-dk-onnx",
            "quantization": "int8"})

    def test_english_gets_the_small_parakeet(self):
        self.assertEqual(self._stt("en-US")["ovos-stt-plugin-onnx-asr"]["model"],
                         "OpenVoiceOS/nvidia-parakeet-tdt_ctc-110m-onnx")

    def test_a_language_without_a_browser_preset_keeps_its_offline_one(self):
        self.assertEqual(self._stt("nl-NL")["module"], "ovos-stt-plugin-onnx-asr")

    def test_browser_and_gpu_do_not_go_together(self):
        self.assertNotEqual(self._run("--lang", "da-DK", "--browser", "--gpu").returncode, 0)

    def test_browser_and_online_do_not_go_together(self):
        self.assertNotEqual(self._run("--lang", "da-DK", "--browser", "--online").returncode, 0)
