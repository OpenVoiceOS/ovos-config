# ovos-config
<!-- agent-hint
covers: what ovos-config is, how to install it, and where each topic is documented
source: pyproject.toml, ovos_config/config.py, ovos_config/locations.py, ovos_config/__main__.py
generated: no
verify: python3 docs/check_examples.py
see: docs/index.md
-->

`ovos-config` is the configuration library of [OpenVoiceOS](https://github.com/OpenVoiceOS). It holds the default `mycroft.conf`, merges your configuration files over it, and gives the `ovos-config` command.

## Install

```bash
uv pip install --prerelease=allow ovos-config
```

These pages describe the 3.x releases, and PyPI has them only as prereleases. Install the package in the environment that runs OpenVoiceOS.

## Quickstart

Put only the settings that you change in `~/.config/mycroft/mycroft.conf`:

```json
{
  "lang": "pt-PT"
}
```

Read the merged configuration from Python:

```python
from ovos_config import Configuration

config = Configuration()
print(config["lang"])         # the value from your file
print(config["date_format"])  # "MDY" from the default file, unless one of your files sets it
```

Or use the command:

```bash
ovos-config get -k date_format
ovos-config show --section tts
ovos-config autoconfigure --lang pt-PT --offline --male
```

`autoconfigure` replaces the `tts` and `stt` sections of your file. Read [docs/autoconfigure.md](docs/autoconfigure.md) before you run it.

Your file wins over the files of the system and over the default file. [docs/config-stack.md](docs/config-stack.md) gives each file and its priority.

## Documentation

| Page | What you get there |
| :--- | :--- |
| [Configuration files](docs/config-stack.md) | The layers, their paths, the merge rules and the administrator limits |
| [Default settings](docs/default-config.md) | The main keys of the default file and their values |
| [Command line](docs/cli.md) | `get`, `set`, `show` and `telemetry` |
| [Autoconfigure](docs/autoconfigure.md) | Language, engine and platform presets |
| [Python API](docs/python.md) | `Configuration`, runtime changes and bus messages |
| [Prerelease quirks](docs/prerelease-quirks.md) | What differs from the stable release |
| [OVOS technical manual: Configuration Management](https://openvoiceos.github.io/beta-technical-manual/config/) | How configuration works in a full OpenVoiceOS system |

## Community

Ask in the [OpenVoiceOS Matrix room](https://matrix.to/#/#OpenVoiceOS-general:matrix.org) or in [GitHub Discussions](https://github.com/OpenVoiceOS/OpenVoiceOS/discussions). Report a bug as an issue on this repository.

## Credits

Parts of this library come from Mycroft core. `config.py`, `locations.py` and `models.py` keep the copyright notice of Mycroft AI Inc.

## License

Apache License 2.0. See [LICENSE](LICENSE).
