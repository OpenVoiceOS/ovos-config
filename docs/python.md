# Python API
<!-- agent-hint
covers: the Configuration class, runtime changes, saved changes, bus messages, path helpers and deprecated names
source: ovos_config/config.py, ovos_config/models.py, ovos_config/locations.py, ovos_config/locale.py, ovos_config/meta.py
generated: no
verify: python3 docs/check_examples.py
see: config-stack.md, prerelease-quirks.md
-->

This page is for authors of skills, plugins and services that read or change settings.

## Read the configuration

`Configuration` is a subclass of `dict` that holds the merged result of all [layers](config-stack.md).

```python
from ovos_config import Configuration

config = Configuration()
tts_module = config["tts"]["module"]
```

- `config[key]`, `keys()`, `items()`, `values()` and iteration read the latest merged result.
- `config[key]` gives `None` for a key that no layer has.
- `get()` and `in` do not refresh the object. They see the values from its creation or from its last read of the kind above. In a long-running program, use `config[key]`.
- Treat the values as read only. A write into a nested section is not a supported change.

## Set a value while the program runs

An assignment to a top-level key writes to the runtime patch layer. It changes no file.

```python
from ovos_config import Configuration

config = Configuration()
config["tts"] = {**config["tts"], "module": "ovos-tts-plugin-phoonnx"}
```

When a bus is connected, the assignment also sends `configuration.patch` to the other programs. `config.update()` sets the value only in this program. A second patch of the same top-level key replaces the first in the patch layer. A nested value that only the first patch sets can stay in the merged result. See [issue #363](https://github.com/OpenVoiceOS/ovos-config/issues/363).

You cannot delete a key. `pop(key)` sets the runtime value to `None`.

## Save a value

Components save their own settings in `runtime.conf`, with `update_assistant_config`. The user file stays as the user wrote it.

```python
from ovos_config.config import update_assistant_config

update_assistant_config({"location": {"timezone": {"code": "Europe/Lisbon"}}})
```

The call reads the file, merges your values into it and writes it. It skips the keys in `system.protected_keys.assistant`.

`update_assistant_config(config, bus)` also sends `configuration.patch`. A program that listens puts the values in its patch layer, and that layer is above the user file. So the value wins over the user file in that program. A restart of the program ends this. `configuration.patch.clear` and `reset()` can leave a nested value in place. See [issue #363](https://github.com/OpenVoiceOS/ovos-config/issues/363).

The first load of the assistant layer also takes over a legacy `web_cache.json`. It adds the keys that `runtime.conf` does not have. It then renames the file to `web_cache.json.migrated`.

## Follow changes

```python
from ovos_config import Configuration


def on_change():
    print(Configuration()["lang"])


Configuration.set_config_watcher(on_change)
```

| Method | What it does |
| :--- | :--- |
| `set_config_watcher(callback)` | Watches all files except the default file. It calls `callback` with no argument after a value from one of them changes |
| `set_config_update_handlers(bus)` | Listens to the bus messages below and starts the file watcher |
| `deregister_bus()` | Removes the bus listeners |
| `reload()` | Reads the changed files again |
| `reset()` | Empties the patch layer and reads the changed files again |

These limits apply:

- The watcher reports no change on macOS. Call `reload()` there. See [issue #120](https://github.com/OpenVoiceOS/ovos-config/issues/120).
- The watcher does not watch a file whose folder does not exist when the watch starts.
- The watcher does not see a file that a program replaces with a rename. [Issue #374](https://github.com/OpenVoiceOS/ovos-config/issues/374) states this.
- The removal of a top-level key from a file does not call `callback`.
- `reset()` can leave a nested value from a patch in place. See [issue #363](https://github.com/OpenVoiceOS/ovos-config/issues/363).

## Bus messages

| Message | Effect in a program that listens |
| :--- | :--- |
| `configuration.updated` | Reads the changed files again |
| `configuration.patch` | Puts `data["config"]` in the patch layer |
| `configuration.patch.clear` | Empties the patch layer |
| `configuration.cache.clear` | Drops the merged result and reads the changed files again |

## One file

`LocalConf` is a dictionary that reads one file. `merge()` adds values, and `store()` writes the file.

```python
from ovos_config import LocalConf

conf = LocalConf("/tmp/example.conf")
conf.merge({"lang": "pt-PT"})
conf.store()
```

`store()` writes JSON, or YAML for a `.yml` or `.yaml` file name. It does not keep comments. It writes the file in place, so an interrupted write can leave a cut file. See [issue #374](https://github.com/OpenVoiceOS/ovos-config/issues/374).

## Paths and locale

| Name | Module | What it gives |
| :--- | :--- | :--- |
| `DEFAULT_CONFIG` | `ovos_config.locations` | Path of the default file |
| `DISTRIBUTION_CONFIG` | `ovos_config.locations` | Path of the distribution file |
| `SYSTEM_CONFIG` | `ovos_config.locations` | Path of the system file |
| `ASSISTANT_CONFIG` | `ovos_config.locations` | Path of `runtime.conf` |
| `USER_CONFIG` | `ovos_config.locations` | Path of the user file |
| `get_config_tz` | `ovos_config.locale` | Time zone of `location.timezone.code` |
| `get_valid_languages` | `ovos_config.locale` | Set of `lang` and `secondary_langs` |

## Deprecated names

Each of these names gives a deprecation warning. `update_assistant_config` writes `runtime.conf`, not the user file.

| Deprecated name | Use instead |
| :--- | :--- |
| `MycroftDefaultConfig` | `DefaultConfig` |
| `OvosDistributionConfig` | `DistributionConfig` |
| `MycroftSystemConfig` | `SystemConfig` |
| `MycroftUserConfig` | `UserConfig` |
| `MycroftXDGConfig` | `UserConfig` |
| `RemoteConf` | nothing, there is no remote configuration |
| `load_config_stack` | `Configuration.load_all_configs` |
| `read_mycroft_config` | `Configuration()` |
| `update_mycroft_config` | `update_assistant_config` |
| `get_webcache_location` | nothing |
| `find_default_config` | `ovos_config.locations.DEFAULT_CONFIG` |
| `get_full_lang_code` | nothing |
| `get_primary_lang_code` | nothing |
| `get_default_lang` | `Configuration()["lang"]` |
| `set_default_lang` | nothing |
| `get_default_tz` | `get_config_tz` |
| `set_default_tz` | `get_config_tz` |
| `load_languages` | nothing |
| `load_language` | nothing |
| `setup_locale` | nothing |
| `set_default_lf_lang` | nothing |
| `save_ovos_config` | nothing |
| `get_ovos_default_config_paths` | nothing |
| `is_using_xdg` | nothing |

The module `ovos_config.ovos` is also deprecated. Import from `ovos_config.meta`.

---
[← Autoconfigure](autoconfigure.md) · [Home](index.md) · [Next →](prerelease-quirks.md)
