"""A write into a nested value of Configuration() survives the next merge."""
import threading
from unittest.mock import patch

import pytest
from ovos_utils.fakebus import Message

from ovos_config.config import Configuration
from ovos_config.models import LocalConf


def _layer(content):
    layer = LocalConf(None)
    layer.update(content)
    return layer


@pytest.fixture
def layers(monkeypatch):
    """A default layer and a user layer, and no other content."""
    default = _layer({"tts": {"module": "a", "a": {"voice": "x"}},
                      "hotwords": {"stop": {"active": False}}})
    user = _layer({"tts": {"module": "b"}, "only_user": {"key": 1}})
    for name in ("distribution", "system", "assistant"):
        monkeypatch.setattr(Configuration, name, _layer({}))
    monkeypatch.setattr(Configuration, "xdg_configs", [user])
    monkeypatch.setattr(Configuration, "_warned_paths", set())
    monkeypatch.setattr(Configuration, "default", default)
    Configuration.patch_clear(None)
    yield default, user
    Configuration.patch_clear(None)


def merge_again():
    Configuration._invalidate_cache()
    return Configuration.load_all_configs()


@pytest.fixture
def warnings():
    with patch("ovos_config.config.LOG.warning") as mock:
        yield mock


def test_a_write_survives_later_merges(layers, warnings):
    Configuration()["tts"]["a"]["voice"] = "y"
    Configuration()["tts"]["new"] = {"deep": {"key": 1}}
    for _ in range(3):
        merge_again()
        assert Configuration()["tts"] == {
            "module": "b", "a": {"voice": "y"}, "new": {"deep": {"key": 1}}}
    default, user = layers
    assert default["tts"] == {"module": "a", "a": {"voice": "x"}}
    assert user["tts"] == {"module": "b"}


def test_a_write_to_a_top_key_keeps_it(layers, warnings):
    Configuration()["tts"]["a"]["voice"] = "y"
    Configuration()["lang"] = "pt-PT"
    assert Configuration()["tts"]["a"]["voice"] == "y"


def test_an_added_list_item_survives(layers, warnings):
    layers[0]["pipeline"] = {"stages": ["one"]}
    merge_again()
    Configuration()["pipeline"]["stages"].append("two")
    merge_again()
    assert Configuration()["pipeline"]["stages"] == ["one", "two"]
    assert layers[0]["pipeline"]["stages"] == ["one"]


def test_one_warning_for_each_key_path(layers, warnings):
    Configuration()["tts"]["a"]["voice"] = "secret"
    Configuration()["hotwords"]["stop"]["active"] = True
    for _ in range(3):
        merge_again()
    Configuration()["tts"]["a"]["voice"] = "secret 2"
    merge_again()
    messages = [call.args[0] for call in warnings.call_args_list]
    assert len(messages) == 2
    assert sum("tts:a:voice" in m for m in messages) == 1
    assert sum("hotwords:stop:active" in m for m in messages) == 1
    assert not any("secret" in m for m in messages)
    assert Configuration()["tts"]["a"]["voice"] == "secret 2"


def test_no_warning_without_a_nested_write(layers, warnings):
    Configuration()["tts"] = {**Configuration()["tts"], "module": "c"}
    Configuration.patch(Message("configuration.patch",
                                {"config": {"hotwords": {"stop": {"active": True}}}}))
    merge_again()
    assert Configuration()["tts"]["module"] == "c"
    warnings.assert_not_called()


def test_the_value_of_the_user_wins(layers, warnings):
    Configuration()["tts"]["module"] = "c"
    merge_again()
    assert Configuration()["tts"]["module"] == "b"


def test_a_section_that_only_the_user_has(layers, warnings):
    Configuration()["only_user"]["key"] = 2
    merge_again()
    assert Configuration()["only_user"]["key"] == 2
    # the user changes the file afterwards
    layers[1]["only_user"]["key"] = 3
    merge_again()
    assert Configuration()["only_user"]["key"] == 3
    # and a new write counts again
    Configuration()["only_user"]["key"] = 4
    merge_again()
    assert Configuration()["only_user"]["key"] == 4


def test_a_deleted_key_stays_deleted(layers, warnings):
    del Configuration()["tts"]["a"]["voice"]
    Configuration()["hotwords"].pop("stop")
    for _ in range(2):
        merge_again()
        assert Configuration()["tts"]["a"] == {}
        assert Configuration()["hotwords"] == {}


def test_a_written_key_can_be_deleted(layers, warnings):
    Configuration()["tts"]["new"] = {"key": 1}
    merge_again()
    Configuration()["tts"]["new"]["key"] = 2
    merge_again()
    assert Configuration()["tts"]["new"] == {"key": 2}
    Configuration()["tts"].pop("new")
    for _ in range(2):
        merge_again()
        assert "new" not in Configuration()["tts"]


def test_a_runtime_patch_is_not_kept(layers, warnings):
    Configuration.patch(Message("configuration.patch",
                                {"config": {"tts": {"a": {"voice": "patched"}}}}))
    assert Configuration()["tts"]["a"]["voice"] == "patched"
    Configuration()["hotwords"]["stop"]["active"] = True
    merge_again()
    Configuration.patch_clear(None)
    assert Configuration()["tts"]["a"]["voice"] == "x"
    assert Configuration()["hotwords"]["stop"]["active"] is True


def test_a_held_section_that_does_not_change_takes_writes(layers, warnings):
    held = Configuration()["tts"]
    for _ in range(5):
        Configuration()["lang"] = "pt-PT"
        merge_again()
    held["module_of_program"] = "z"
    merge_again()
    assert Configuration()["tts"]["module_of_program"] == "z"


def test_a_write_into_an_old_section_is_lost(layers, warnings):
    """The known gap: the section changed several times since the program
    took it."""
    held = Configuration()["tts"]
    for speed in range(5):
        Configuration()["tts"] = {"speed": speed}
        merge_again()
    held["module_of_program"] = "z"
    merge_again()
    assert "module_of_program" not in Configuration()["tts"]


def test_a_write_during_a_merge_is_kept(layers, warnings):
    """The other thread writes after the merge has read the layers."""
    held = Configuration()["tts"]
    original = Configuration._publish_cache

    def publish(*args):
        writer = threading.Thread(target=held.update, args=({"late": 1},))
        writer.start()
        writer.join()
        original(*args)

    with patch.object(Configuration, "_publish_cache", staticmethod(publish)):
        merge_again()
    assert Configuration()["tts"]["late"] == 1
    merge_again()
    assert Configuration()["tts"]["late"] == 1


def test_writers_and_merges_in_parallel(layers, warnings):
    """A merge does not raise while other threads write."""
    errors = []
    stop = threading.Event()

    def run(work):
        try:
            work()
        except Exception as e:
            errors.append(e)

    def write(name):
        for i in range(100):
            new = {}
            Configuration()["tts"][name] = new
            for key in range(50):
                new[key] = i

    def merge():
        while not stop.is_set():
            merge_again()

    merger = threading.Thread(target=run, args=(merge,))
    writers = [threading.Thread(target=run, args=(lambda n=n: write(n),))
               for n in ("one", "two")]
    for thread in [merger, *writers]:
        thread.start()
    for thread in writers:
        thread.join(60)
    stop.set()
    merger.join(60)
    assert errors == []
    assert not any(t.is_alive() for t in [merger, *writers])


def test_the_copy_shares_no_container():
    from ovos_config.config import _copy_containers
    source = {"a": {"b": 1}, "c": [1, {"d": 2}]}
    copy = _copy_containers(source)
    source["a"]["b"] = source["c"][1]["d"] = 3
    assert copy == {"a": {"b": 1}, "c": [1, {"d": 2}]}
