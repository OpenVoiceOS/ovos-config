# Configuration files
<!-- agent-hint
covers: the configuration layers, their paths, the merge rules, environment variables, administrator limits and reload behaviour
source: ovos_config/config.py, ovos_config/models.py, ovos_config/locations.py, ovos_config/meta.py
generated: no
verify: python3 docs/check_examples.py
see: default-config.md, python.md
-->

This page tells you which files `ovos-config` reads and which value wins. Read it when a setting does not have the value that you expect.

## Layers

The merge starts with layer 1. Each higher layer replaces the values of the lower layers.

| Priority | Layer | Path | Path variable | Who writes it |
| :--- | :--- | :--- | :--- | :--- |
| 1 | default | `ovos_config/mycroft.conf` in the package | `OVOS_DEFAULT_CONFIG` | read only |
| 2 | distribution | `/usr/share/mycroft/mycroft.conf` | `OVOS_DISTRIBUTION_CONFIG` | image maintainer, read only at run time |
| 3 | system | `/etc/mycroft/mycroft.conf` | `MYCROFT_SYSTEM_CONFIG` | administrator, read only at run time |
| 4 | assistant | `~/.config/mycroft/runtime.conf` | `XDG_CONFIG_HOME` | OpenVoiceOS components |
| 5 | system-wide XDG | `/etc/xdg/mycroft/mycroft.conf` | `XDG_CONFIG_DIRS` | administrator |
| 6 | user | `~/.config/mycroft/mycroft.conf` | `XDG_CONFIG_HOME` | you |
| 7 | runtime patch | memory only | | programs, while they run |

A layer with no file adds nothing. The merge does not include `~/.mycroft/mycroft.conf`.

## Merge rules

- A section (a JSON object) merges key by key. You set only the keys that you change.
- Text, numbers, lists and `null` replace the lower value.
- A list in a higher layer replaces the whole list. To add one item, write the full list.

For example, this user file changes one value and keeps the rest of `tts`:

```json
{
  "tts": {
    "module": "ovos-tts-plugin-phoonnx"
  }
}
```

## File format

A file name that ends in `.yml` or `.yaml` holds YAML. All other files hold JSON. In a JSON file, a line that starts with `//` or `#` is a comment. A comment after a value on the same line makes the file invalid.

When a file does not parse, the program takes no values from it and writes the error to the log. `ovos-config set`, `telemetry` and `autoconfigure` write over a user file that does not parse. Correct the file, or copy it, before you run these commands.

## Environment variables

`ovos-config` reads these variables when a program imports it. Set them before the program starts.

| Variable | Default | Effect |
| :--- | :--- | :--- |
| `OVOS_CONFIG_BASE_FOLDER` | `mycroft` | The folder name in the distribution, system, assistant, XDG and user paths, and in the default path of `web_cache.json` |
| `OVOS_CONFIG_FILENAME` | `mycroft.conf` | The file name in the distribution, system, XDG and user paths |
| `OVOS_DEFAULT_CONFIG` | the file in the package | The full path of the default file |
| `OVOS_DISTRIBUTION_CONFIG` | `/usr/share/mycroft/mycroft.conf` | The full path of the distribution file |
| `MYCROFT_SYSTEM_CONFIG` | `/etc/mycroft/mycroft.conf` | The full path of the system file |
| `MYCROFT_WEB_CACHE` | `~/.config/mycroft/web_cache.json` | The legacy cache file that the assistant layer [takes over](python.md#save-a-value) |

`XDG_CONFIG_HOME` and `XDG_CONFIG_DIRS` have their usual meaning. When `XDG_CONFIG_DIRS` names more than one folder, a later folder wins over an earlier one.

## Administrator limits

The `system` section limits what the higher layers can change. `ovos-config` takes this section from the distribution file. When that file has none, it takes the section of the system file. When both have none, it takes the section of the default file. The sections do not merge.

| Key | Default | Effect |
| :--- | :--- | :--- |
| `system.disable_user_config` | `false` | When `true`, the merge skips the distribution file, the XDG files, the user file and the runtime patches |
| `system.protected_keys.user` | `[]` | The merge ignores these keys in the distribution file, the XDG files, the user file and the runtime patches |
| `system.protected_keys.assistant` | `[]` | The merge ignores these keys in `runtime.conf`, and `update_assistant_config` does not write them |

A colon separates the levels of a nested key. This system file locks the bus address against the user file:

```json
{
  "system": {
    "protected_keys": {
      "user": ["websocket:host"]
    }
  }
}
```

A protected key stays in the file on disk. Only the merged result ignores it.

## Changes while a program runs

A program reads the files at import and keeps the merged result. To get later changes, a program does one of these:

- calls `Configuration.set_config_update_handlers(bus)`, which also watches the files
- calls `Configuration.set_config_watcher()`
- calls `Configuration.reload()`

See [Python API](python.md) for each method.

These limits apply to a running program. A restart removes the first two.

- A key that you remove from a file can stay in the merged result.
- `configuration.patch.clear` and `reset()` can leave a nested value from a patch in place. See [issue #363](https://github.com/OpenVoiceOS/ovos-config/issues/363).
- The file watcher reports no change on macOS. See [issue #120](https://github.com/OpenVoiceOS/ovos-config/issues/120).

---
[← Home](index.md) · [Home](index.md) · [Next →](default-config.md)
