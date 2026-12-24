"""The merge of the config layers changes none of them."""
from copy import deepcopy

from ovos_utils.fakebus import Message


def _layer(content):
    from ovos_config.models import LocalConf
    layer = LocalConf(None)
    layer.update(content)
    return layer


def test_a_later_layer_does_not_write_into_an_earlier_one():
    from ovos_config.config import Configuration
    first = _layer({"tts": {"module": "a", "a": {"voice": "x"}}, "hotwords": ["one"]})
    second = _layer({"tts": {"module": "b", "a": {"speed": 2}}})
    before = deepcopy(dict(first)), deepcopy(dict(second))

    merged = Configuration.filter_and_merge([first, second])

    assert merged["tts"] == {"module": "b", "a": {"voice": "x", "speed": 2}}
    assert (dict(first), dict(second)) == before


def test_a_change_of_the_result_does_not_reach_a_layer():
    from ovos_config.config import Configuration
    layer = _layer({"tts": {"module": "a"}, "hotwords": ["one"]})

    merged = Configuration.filter_and_merge([layer])
    merged["tts"]["module"] = "b"
    merged["hotwords"].append("two")

    assert dict(layer) == {"tts": {"module": "a"}, "hotwords": ["one"]}


def test_patch_clear_restores_the_value_of_the_file(monkeypatch):
    from ovos_config.config import Configuration
    from ovos_config.models import DefaultConfig
    user = _layer({"intents": {"persona": {"default_persona": "Alice"}}})
    monkeypatch.setattr(Configuration, "default", DefaultConfig())
    monkeypatch.setattr(Configuration, "xdg_configs", [user])

    def persona():
        return Configuration()["intents"]["persona"]["default_persona"]

    Configuration.patch(Message("configuration.patch", {
        "config": {"intents": {"persona": {"default_persona": "Bob"}}}}))
    assert persona() == "Bob"
    Configuration.patch_clear(None)
    assert persona() == "Alice"
    assert user["intents"]["persona"]["default_persona"] == "Alice"
