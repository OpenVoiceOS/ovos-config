# Command line
<!-- agent-hint
covers: the get, set, show and telemetry commands of ovos-config
source: ovos_config/__main__.py
generated: no
verify: python3 docs/check_examples.py
see: autoconfigure.md, config-stack.md
-->

The `ovos-config` command reads and changes settings from a terminal. `ovos-config --help` lists the commands, and each command accepts `--help`.

## Options

| Command | Option | Effect |
| :--- | :--- | :--- |
| `get` | `-k`, `--key` | The key to search for (required) |
| `set` | `-k`, `--key` | The key to change (required) |
| `set` | `-v`, `--value` | The value to write. Without it, the command asks |
| `show` | `-u`, `--user` | Show only the user file |
| `show` | `-s`, `--system` | Show only the system file |
| `show` | `-a`, `--assistant` | Show only `runtime.conf` |
| `show` | `--section` | Show one section |
| `show` | `-l`, `--list-sections` | List the sections |
| `telemetry` | `-e`, `--enable` | Add the intent data server to your file |
| `telemetry` | `-d`, `--disable` | Remove the intent data server from your file |

The options of `autoconfigure` are on [their own page](autoconfigure.md).

## get

```bash
ovos-config get -k lang
ovos-config get -k /tts/module
```

`get` searches the merged configuration and prints one line for each match: `Value: <value>, found in /<path>`. When nothing matches, it prints `No key with the name <key> found`.

- A match ignores letter case and accepts a part of a name. `lang` also matches `secondary_langs`.
- A `/` separates the levels. `tts/mod` matches a key that contains `mod` in a section that contains `tts`.
- A first `/` fixes the depth of the path. Each part can still be a part of a name, so `/tts/module` also matches `tts/fallback_module`.

## set

```bash
ovos-config set -k gui
ovos-config set -k blacklisted_skills -v my-skill.author
```

`set` searches the merged configuration for keys that hold a value, not a section. It writes the result to your user file. When more than one key matches, the command shows a table and asks which one to change. It cannot create a key that no file has.

The type of the value in use decides the type that `set` writes:

| Type in use | What `set` accepts |
| :--- | :--- |
| text | any value |
| boolean | `true`, `True`, `1`, `on`, `false`, `False`, `0` or `off` |
| integer | a whole number |
| decimal number | a number |
| list | one item, which the command adds to the list in your file |

- When your file does not have the list, `set` writes a list with only your item. That list replaces the default list.
- `set` writes `null` for a key whose value is `null`. Edit the file to change such a key.
- `set` writes the file again, so the comments in it are lost.

## show

```bash
ovos-config show
ovos-config show -l
ovos-config show -u --section base
```

`show` prints a table of the merged configuration, or of one file with `-u`, `-s` or `-a`. `--section` accepts a section name of the merged configuration. The name `base` gives the values that are not in a section.

With `-s`, a nested section of the system file can also show values of a higher layer. See [issue #378](https://github.com/OpenVoiceOS/ovos-config/issues/378).

## telemetry

```bash
ovos-config telemetry --enable
ovos-config telemetry --disable
```

`--enable` adds `https://metrics.openvoiceos.pt/intents` to `open_data.intent_urls` in your user file. While that list has a URL, `ovos-core` sends each utterance that a pipeline stage matches to each URL in the list. The data also holds the intent name, the language, the match data, the pipeline and the `ovos-core` version. The default list is empty, so nothing is sent until you add a server.

Each run of `telemetry` removes the URL `https://metrics.tigregotico.pt/intents` from your file, prints the list and saves the file.

---
[← Default settings](default-config.md) · [Home](index.md) · [Next →](autoconfigure.md)
