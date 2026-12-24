"""A cleared runtime patch goes away, and everything else stays in the merge.

The imports are in the functions, because another test module reloads
``ovos_config.config``.
"""
import json
import threading

import pytest


@pytest.fixture
def config(tmp_path, monkeypatch):
    """Configuration with only the layers that ``config.layers`` sets."""
    from ovos_config.config import Configuration
    from ovos_config.models import LocalConf

    def layer(name, content):
        path = tmp_path / f"{name}.json"
        path.write_text(json.dumps(content))
        return LocalConf(str(path))

    def layers(default, user):
        Configuration.reset()
        monkeypatch.setattr(Configuration, "default", layer("default", default))
        monkeypatch.setattr(Configuration, "xdg_configs", [layer("user", user)])
        Configuration._invalidate_cache()

    for name in ("distribution", "system", "assistant"):
        monkeypatch.setattr(Configuration, name, LocalConf(str(tmp_path / f"no-{name}.json")))
    monkeypatch.setattr(Configuration, "layers", staticmethod(layers), raising=False)
    yield Configuration
    Configuration.reset()


def send_patch(config, content):
    from ovos_utils.fakebus import FakeMessage
    config.patch(FakeMessage("configuration.patch", {"config": content}))


def change_user_file(config, content):
    """Write the user file and tell the configuration, as the watcher does."""
    user = config.xdg_configs[0]
    with open(user.path, "w") as f:
        json.dump(content, f)
    user._last_loaded = None
    config._on_file_change(user.path)


def merge_again(config):
    config._invalidate_cache()
    config()


# --- a cleared patch

@pytest.mark.parametrize("default, user", [
    ({"s": {"x": 1}}, {}),
    ({"s": {"x": 0}}, {"s": {"x": 1}}),
    ({}, {"s": {"x": 1}}),
])
def test_clear_restores_the_file_value(config, default, user):
    config.layers(default, user)
    send_patch(config, {"s": {"x": 2}})
    assert config()["s"] == {"x": 2}
    config.patch_clear(None)
    assert config()["s"] == {"x": 1}


def test_clear_removes_a_key_that_no_file_has(config):
    config.layers({"s": {"x": 1}}, {})
    send_patch(config, {"s": {"new": 2, "part": {"a": 1}}, "t": {"b": 1}})
    assert config()["s"] == {"x": 1, "new": 2, "part": {"a": 1}}
    config.patch_clear(None)
    assert config()["s"] == {"x": 1}
    assert "t" not in config.load_all_configs()


def test_clear_after_two_patches_of_the_same_key(config):
    config.layers({"s": {"x": 1}}, {})
    send_patch(config, {"s": {"x": 2}})
    config()
    send_patch(config, {"s": {"x": 3}})
    assert config()["s"] == {"x": 3}
    config.patch_clear(None)
    assert config()["s"] == {"x": 1}


@pytest.mark.parametrize("patches", [
    [{"s": 5}],
    [{"s": {"p": 5}}],
    [{"s": {"p": 5}}, {"s": {"p": {"b": 7}}}, {"s": {"p": {"c": 8}}}],
    [{"s": {"p": {"a": 7}}}, {"s": {"p": 5}}],
])
def test_clear_restores_a_section_that_a_value_replaced(config, patches):
    config.layers({"s": {"p": {"a": 1}}}, {})
    for content in patches:
        send_patch(config, content)
        config()
    config.patch_clear(None)
    assert config()["s"] == {"p": {"a": 1}}


def test_clear_restores_the_user_value_that_changed_meanwhile(config):
    config.layers({"s": {"x": 0}}, {"s": {"x": 1}})
    send_patch(config, {"s": {"x": 2}})
    config()
    change_user_file(config, {"s": {"x": 4}})
    assert config()["s"] == {"x": 2}
    config.patch_clear(None)
    assert config()["s"] == {"x": 4}


def test_clear_keeps_a_later_write_of_a_program(config):
    config.layers({"s": {"x": 1}}, {})
    send_patch(config, {"s": {"x": 2}})
    config()["s"]["x"] = 9
    config.patch_clear(None)
    assert config()["s"] == {"x": 9}


def test_reset_restores_the_file_value(config):
    config.layers({"s": {"x": 1}}, {})
    config()["s"] = {"x": 2}
    assert config()["s"] == {"x": 2}
    config.reset()
    assert config()["s"] == {"x": 1}


def test_the_notes_do_not_grow(config):
    config.layers({"s": {}}, {"u": {}})
    for i in range(300):
        send_patch(config, {"s": {f"k{i}": i}, "u": {"x": i}})
        # the patch sets its own key again, but not the key of the last round
        config()["s"].pop(f"k{i - 1}", None)
        change_user_file(config, {"u": {"y": i}})
        assert config()["s"] == {f"k{i}": i}
    assert len(config._replaced_by_patch) <= 2


# --- what a clear must not change: these values are the same without the notes

def test_a_second_patch_of_a_section_keeps_the_first(config):
    config.layers({"s": {}}, {})
    send_patch(config, {"s": {"a": 1}})
    config()
    send_patch(config, {"s": {"b": 2}})
    assert config()["s"] == {"a": 1, "b": 2}


def test_an_old_object_and_a_held_section_see_a_patch(config):
    config.layers({"s": {"x": 1}}, {})
    old, held = config(), config()["s"]
    send_patch(config, {"s": {"x": 2}})
    config()
    assert (old.get("s")["x"], old["s"]["x"], held["x"]) == (2, 2, 2)


def test_an_old_object_and_a_held_section_see_a_changed_file(config):
    config.layers({"stt": {"module": "a"}}, {"stt": {"module": "b"}})
    old, held = config(), config()["stt"]
    change_user_file(config, {"stt": {"module": "c"}})
    config()
    assert old.get("stt")["module"] == "c"
    assert held["module"] == "c"


@pytest.mark.parametrize("default, user, expected", [
    ({"s": {"x": 1}}, {"s": {"x": 5}}, 5),
    ({"a": {}}, {"s": {"x": 5}}, 9),
    ({"s": {"x": 1}}, {}, 9),
])
def test_a_nested_write(config, default, user, expected):
    config.layers(default, user)
    config()["s"]["x"] = 9
    merge_again(config)
    assert config()["s"]["x"] == expected


@pytest.mark.parametrize("default, user, expected", [
    ({"s": {"l": ["a"]}}, {}, ["a", "c"]),
    ({"s": {"l": ["a"]}}, {"s": {"l": ["b"]}}, ["b", "c"]),
    ({"s": {"y": 1}}, {"s": {"l": ["b"]}}, ["b", "c"]),
])
def test_an_append_to_a_list(config, default, user, expected):
    config.layers(default, user)
    config()["s"]["l"].append("c")
    merge_again(config)
    assert config()["s"]["l"] == expected


def test_an_append_to_a_list_at_the_top(config):
    config.layers({}, {"l": ["b"]})
    config()["l"].append("c")
    merge_again(config)
    assert config()["l"] == ["b", "c"]


def test_a_write_back_to_the_default_value(config):
    config.layers({"s": {"x": 1}}, {})
    for value in (2, 1):
        config()["s"]["x"] = value
        merge_again(config)
    assert config()["s"]["x"] == 1


def test_a_deleted_section(config):
    config.layers({"s": {"p": {"a": 1}, "q": 1}}, {})
    del config()["s"]["p"]
    merge_again(config)
    assert config()["s"] == {"q": 1}

    config.layers({"s": {"p": {"a": 1}}}, {"s": {"p": {"b": 2}}})
    del config()["s"]["p"]
    merge_again(config)
    assert config()["s"] == {"p": {"b": 2}}


def test_writes_before_and_after_a_changed_file(config):
    config.layers({"s": {"x": 1}}, {"s": {"k": 1}})
    config()["s"]["y"] = 2
    change_user_file(config, {"s": {"k": 7}})
    config()["s"]["z"] = 3
    merge_again(config)
    assert config()["s"] == {"x": 1, "k": 7, "y": 2, "z": 3}


def test_a_write_through_an_old_object_after_patches(config):
    config.layers({"s": {"x": 1}}, {})
    old = config()
    for value in (2, 3, 4):
        config()["s"] = {"x": value}
        config()
    old.get("s")["w"] = 1
    merge_again(config)
    assert config()["s"] == {"x": 4, "w": 1}


def test_threads_that_write_and_merge(config):
    config.layers({"s": {}}, {})
    errors = []

    def write(name):
        try:
            for i in range(200):
                config()["s"][f"{name}-{i}"] = i
                send_patch(config, {"t": {name: i}})
                config()
        except Exception as e:
            errors.append(e)

    threads = [threading.Thread(target=write, args=(n,)) for n in "abc"]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == []
    assert len(config()["s"]) == 600
