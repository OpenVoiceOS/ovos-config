"""Removing a key of ``Configuration()``.

Imports are inside the functions: test_locations.py reloads ``ovos_config.config``.
"""
from unittest import TestCase
from unittest.mock import patch

import pytest


def _config_cls():
    from ovos_config.config import Configuration
    return Configuration


class TestDeleteKey(TestCase):
    def setUp(self):
        self.Configuration = _config_cls()
        self.Configuration.reset()
        self.addCleanup(self.Configuration.reset)
        self.config = self.Configuration()

    def test_a_runtime_key_is_gone(self):
        other = self.Configuration()
        self.config["runtime_only"] = 1
        self.assertEqual(other["runtime_only"], 1)

        del self.config["runtime_only"]

        self.assertNotIn("runtime_only", self.Configuration())
        self.assertNotIn("runtime_only", self.config.keys())
        self.assertNotIn("runtime_only", list(self.config))
        self.assertNotIn("runtime_only", other.keys())

    def test_a_key_of_a_file_raises_and_stays(self):
        with self.assertRaisesRegex(PermissionError, "lang.*mycroft.conf"):
            del self.config["lang"]
        self.assertEqual(self.config["lang"], "en-US")

    def test_a_runtime_value_over_a_file_raises_and_stays(self):
        self.config["lang"] = "pt-PT"
        with self.assertRaises(PermissionError):
            del self.config["lang"]
        self.assertEqual(self.config["lang"], "pt-PT")

    def test_an_unknown_key_raises(self):
        with self.assertRaises(KeyError):
            del self.config["no_such_key"]

    def test_monkeypatch_restores_a_key_that_did_not_exist(self):
        with pytest.MonkeyPatch.context() as monkeypatch:
            monkeypatch.setitem(self.config, "runtime_only", 1)
            self.assertEqual(self.config["runtime_only"], 1)
        self.assertNotIn("runtime_only", self.Configuration())

    def test_other_processes_get_no_value(self):
        sent = []

        class Bus:
            def emit(self, message):
                sent.append((message.msg_type, message.data))

        self.config["runtime_only"] = 1
        with patch.object(self.Configuration, "bus", Bus()):
            del self.config["runtime_only"]
        self.assertEqual(sent, [("configuration.patch", {"config": {"runtime_only": None}})])
        self.assertNotIn("runtime_only", self.Configuration())

    def test_pop_gives_the_value(self):
        self.config["runtime_only"] = 1
        self.assertEqual(self.config.pop("runtime_only"), 1)
        self.assertNotIn("runtime_only", self.Configuration())

    def test_pop_hides_a_key_of_a_file(self):
        self.assertEqual(self.config.pop("lang", None), "en-US")
        self.assertIsNone(self.Configuration()["lang"])

    def test_pop_of_an_unknown_key(self):
        self.assertEqual(self.config.pop("no_such_key", "default"), "default")
        with self.assertRaises(KeyError):
            self.config.pop("no_such_key")

    def test_setdefault_is_a_runtime_value(self):
        self.config.setdefault("runtime_only", {})["a"] = 1
        self.assertEqual(self.config["runtime_only"], {"a": 1})
        self.assertEqual(self.Configuration()["runtime_only"], {"a": 1})
        self.assertEqual(self.config.setdefault("lang", "pt-PT"), "en-US")

    def test_a_cleared_patch_leaves_no_key(self):
        self.config["runtime_only"] = 1
        self.Configuration.patch_clear(None)
        self.assertNotIn("runtime_only", self.config.keys())
