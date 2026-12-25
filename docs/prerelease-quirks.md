# Prerelease quirks
<!-- agent-hint
covers: the behaviours of a 3.x prerelease that differ from the stable 2.1.1 release
source: ovos_config/config.py, ovos_config/locations.py, ovos_config/__main__.py, ovos_config/mycroft.conf
generated: no
verify: python3 docs/check_examples.py
see: config-stack.md, python.md
-->

This page lists the behaviours of a 3.x prerelease that differ from the stable release 2.1.1. Read it before you move a 2.1.1 system to 3.x. [CHANGELOG.md](../CHANGELOG.md) lists each change by version.

## Layers

- There is no remote configuration. `Configuration` has no `remote` attribute and no `handle_remote_update` method. The bus messages `mycroft.paired` and `mycroft.internet.connected` have no effect on it.
- `disable_remote_config` and `protected_keys.remote` have no effect.
- `runtime.conf` is a layer of its own, above the system file. `protected_keys.assistant` limits it.
- The user file wins over `/etc/xdg/mycroft/mycroft.conf`. In 2.1.1 the `/etc/xdg` file wins.
- `reload()` also reads the distribution file.
- The file watcher also covers `runtime.conf`, and files that do not exist yet when their folder exists.

## Default values

- `gui_websocket.host` is `127.0.0.1`, not `0.0.0.0`. A GUI client on another device cannot connect until you change it. `websocket.host` is `127.0.0.1` in 2.1.1 and in 3.x.
- The settings of four intent stages have other section names under `intents`:

| Section in 2.1.1 | Section in 3.x |
| :--- | :--- |
| `adapt` | `ovos-adapt-pipeline-plugin` |
| `common_query` | `ovos-common-query-pipeline-plugin` |
| `OCP` | `ovos-ocp-pipeline-plugin` |
| `padatious` | `ovos-padatious-pipeline-plugin` |

- The default pipeline also has `ovos-padatious-pipeline-plugin-medium`.
- `hey_mycroft` uses `ovos-ww-plugin-precise-onnx`, with `wakeforge` and `vosk` fallbacks. There are no PocketSphinx wake word entries.
- `wake_up` uses `ovos-ww-plugin-wakeforge`, and there is a `stop_recording` stop word.
- The utterance transformer for cancel commands is `ovos-utterance-cancel-plugin`.
- `listener.vad_pre_wake_enabled` is `true`. `ovos-dinkum-listener` then looks for the wake word only after voice activity detection finds speech. 2.1.1 does not set this key, and the listener then uses `false`.
- There is a `typed_slots_transformers` section, with `ovos-typed-slots-transformer`.

## Command line

- `ovos-config show --assistant` exists, and `ovos-config show --remote` does not.
- `ovos-config telemetry` uses `https://metrics.openvoiceos.pt/intents` and removes the `metrics.tigregotico.pt` URL.
- `autoconfigure` picks a preset file by language distance. It accepts the platform `termux` and refuses an empty `--lang`.

---
[← Python API](python.md) · [Home](index.md)
