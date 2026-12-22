import os
from os.path import dirname, join
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from click.testing import CliRunner

BASE = join(dirname(dirname(dirname(__file__))), "ovos_config", "recommends", "base")
ENGLISH = "OpenVoiceOS/ovos-m2v-intents-en"
MULTILINGUAL = "OpenVoiceOS/ovos-m2v-intents-multilingual"

# language subtag -> folder of the multilingual model that holds its small copy
FOLDERS = {"ca": "ca", "da": "da", "de": "de", "es": "es", "eu": "eu", "eus": "eu",
           "gl": "gl", "nl": "nl", "pt": "pt", "sv": "sv"}


def expected_model(lang):
    primary = lang.split("-")[0]
    if primary == "en":
        return ENGLISH
    if primary in FOLDERS:
        return {"model": MULTILINGUAL, "subfolder": FOLDERS[primary]}
    return MULTILINGUAL


class TestRecommendedM2VModels(TestCase):
    """The plugin loads the recommended model for the language that autoconfigure writes."""

    def model_after_autoconfigure(self, lang, platform, user_config=None):
        # both modules create a Configuration on import, which test_config_patches_filewatch must not find
        from ovos_config import LocalConf
        from ovos_config.__main__ import autoconfigure
        from ovos_m2v_pipeline.model import _resolve_model_id
        with TemporaryDirectory() as tmp:
            path = join(tmp, "mycroft.conf")
            conf = LocalConf(path)
            conf.merge(user_config or {})
            conf.store()
            with patch("ovos_config.__main__.USER_CONFIG", path):
                result = CliRunner().invoke(autoconfigure, ["--lang", lang, "--platform", platform, "--offline"])
            self.assertEqual(result.exit_code, 0, result.output)
            conf = LocalConf(path)
        m2v = conf.get("intents", {}).get("ovos-m2v-pipeline", {})
        return _resolve_model_id(m2v, conf["lang"])

    def test_every_base_file(self):
        langs = [f[:-5] for f in sorted(os.listdir(BASE)) if f.endswith(".conf")]
        for lang in langs + ["eu-ES"]:
            with self.subTest(lang=lang):
                self.assertEqual(self.model_after_autoconfigure(lang, "rpi4"), expected_model(lang))

    def test_every_platform_keeps_the_language_model(self):
        for platform in ("rpi3", "rpi4", "rpi5", "linux", "mac"):
            with self.subTest(platform=platform):
                self.assertEqual(self.model_after_autoconfigure("pt-PT", platform), expected_model("pt-PT"))

    def test_retired_model_is_dropped_and_a_chosen_model_is_kept(self):
        def config(model):
            return {"intents": {"ovos-m2v-pipeline": {"model": model}}}
        self.assertEqual(self.model_after_autoconfigure(
            "eu-ES", "rpi4", config("Jarbas/ovos-model2vec-intents-LaBSE")), expected_model("eu"))
        self.assertEqual(self.model_after_autoconfigure(
            "eu-ES", "rpi4", config("someone/their-model")), "someone/their-model")
