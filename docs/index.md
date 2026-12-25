# ovos-config documentation
<!-- agent-hint
covers: the reading order of the ovos-config docs
source: ovos_config/config.py, ovos_config/__main__.py
generated: no
verify: python3 docs/check_examples.py
see: config-stack.md
-->

`ovos-config` gives every OpenVoiceOS program one merged view of its settings. To install it, see the [README](../README.md#install).

```mermaid
flowchart LR
    D[default mycroft.conf] --> M[Configuration]
    S[distribution and system files] --> M
    R[runtime.conf] --> M
    U[XDG and user files] --> M
    P[runtime patches] --> M
    M --> O[OVOS programs]
```

## Quickstart

Set your language in `~/.config/mycroft/mycroft.conf`, then look at the result:

```bash
ovos-config get -k lang
```

## Pages

| Page | What you get there |
| :--- | :--- |
| [config-stack.md](config-stack.md) | The layers, their paths, the merge rules and the administrator limits |
| [default-config.md](default-config.md) | The main keys of the default file and their values |
| [cli.md](cli.md) | `get`, `set`, `show` and `telemetry` |
| [autoconfigure.md](autoconfigure.md) | Presets by language, engine and platform, and the language table |
| [python.md](python.md) | `Configuration`, runtime changes, bus messages and deprecated names |
| [prerelease-quirks.md](prerelease-quirks.md) | What differs from the stable release |
