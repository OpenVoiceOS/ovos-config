import json
import re
from collections import Counter
from os.path import dirname, join
from unittest import TestCase

CONF = join(dirname(dirname(dirname(__file__))), "ovos_config", "mycroft.conf")


def names(pairs, path, found):
    """Count each full key path, with the repeats that a dictionary would hide."""
    for key, value in pairs:
        full = f"{path}/{key}"
        found[full] += 1
        if isinstance(value, _Pairs):
            names(value, full, found)
    return found


class _Pairs(list):
    """The pairs of one JSON object, apart from a JSON list."""


class TestDefaultConfigKeys(TestCase):
    def setUp(self):
        with open(CONF, encoding="utf-8") as f:
            text = re.sub(r"^\s*(//|#).*$", "", f.read(), flags=re.MULTILINE)
        self.names = names(json.loads(text, object_pairs_hook=_Pairs), "", Counter())

    def test_the_listener_section_names_each_key_once(self):
        repeated = [k for k, n in self.names.items() if n > 1 and k.startswith("/listener/")]
        self.assertEqual(repeated, [])

    def test_a_key_that_no_component_reads_is_not_shipped(self):
        unread = ["/skills/converse/cross_deactivation", "/listener/retry_mic_init", "/ignore_logs",
                  *(f"/listener/VAD/{key}" for key in (
                      "silence_method", "speech_seconds", "silence_seconds", "before_seconds", "min_seconds",
                      "max_current_ratio_threshold", "initial_energy_threshold"))]
        self.assertEqual([k for k in unread if k in self.names], [])
