# Autoconfigure
<!-- agent-hint
covers: the ovos-config autoconfigure command, its presets, and the languages that have presets
source: ovos_config/__main__.py, ovos_config/utils.py, ovos_config/recommends/
generated: no
verify: python3 docs/check_examples.py
see: cli.md, default-config.md
-->

`ovos-config autoconfigure` writes the settings for a language into your user file. It can also set speech engines, a voice and a platform.

```bash
ovos-config autoconfigure --lang pt-PT --offline --male
ovos-config autoconfigure --lang fr-FR --online --female
ovos-config autoconfigure --lang en-US --platform rpi4
```

**This command replaces the `tts` and `stt` sections of your user file.** It does this in every run, also without a voice option. Copy your file first.

## Options

| Command | Option | Effect |
| :--- | :--- | :--- |
| `autoconfigure` | `-l`, `--lang` | Language code (required) |
| `autoconfigure` | `-p`, `--platform` | `rpi3`, `rpi4`, `rpi5`, `linux`, `mac` or `termux` |
| `autoconfigure` | `-hy`, `--hybrid` | Online speech-to-text and offline voice |
| `autoconfigure` | `-on`, `--online` | Online speech-to-text and online voice |
| `autoconfigure` | `-off`, `--offline` | Offline speech-to-text and offline voice |
| `autoconfigure` | `-g`, `--gpu` | Offline mode, with a speech-to-text preset for a GPU |
| `autoconfigure` | `-b`, `--browser` | Offline mode, with a speech-to-text preset small enough for a browser |
| `autoconfigure` | `-m`, `--male` | Set a male voice |
| `autoconfigure` | `-f`, `--female` | Set a female voice |

- Without `--online` or `--offline`, the command uses the hybrid mode and prints a warning. `--online` with `--offline` also gives the hybrid mode.
- Without `--male` or `--female`, the command sets no voice.
- `--gpu` implies `--offline`. It does not work with `--online`, `--hybrid` or an `rpi` platform.
- `--browser` implies `--offline`. It does not work with `--online`, `--hybrid` or `--gpu`. It is for OVOS in a browser (Pyodide), where each model is downloaded into the page: its models are about 135 MB each, at 8 bit. A language without a `browser` preset keeps its offline preset, which can be too big for a browser.

## What the command does

1. It reads your user file.
2. It removes your `tts` and `stt` settings.
3. It merges the presets into your file: language, platform, speech-to-text, voice, GPU and browser. A preset value replaces your value.
4. It sets `lang` to the standard form of your code.
5. When `ovos-plugin-manager` is installed, it lists the speech plugins. It warns when the plugin in `stt.module` or `tts.module` is missing.
6. It saves your file, without its comments. It prints only the language, `tts`, `stt`, unit and format settings.

When a part has no preset for the language, the command prints `ERROR: <part> not available for <lang>` and continues.

## Engines

The command does not install plugins. Install the plugins that your user file names, also the wake word plugins in `hotwords`.

| Preset | Plugin in `recommends/` |
| :--- | :--- |
| `online_stt` | `ovos-stt-plugin-server` |
| `offline_stt` | `ovos-stt-plugin-onnx-asr` |
| `gpu` | `ovos-stt-plugin-onnx-asr` |
| `browser` | `ovos-stt-plugin-onnx-asr` |
| `offline_male`, `offline_female` | `ovos-tts-plugin-phoonnx` |
| `online_male` | `ovos-tts-plugin-edge-tts`, `ovos-tts-plugin-server` |
| `online_female` | `ovos-tts-plugin-edge-tts`, `ovos-tts-plugin-google-tx`, `ovos-tts-plugin-server` |

The `ovos-tts-plugin-phoonnx` plugin is part of the `phoonnx` package.

## Platforms

| Platform | Keys that the preset sets | Purpose |
| :--- | :--- | :--- |
| `linux` | `PHAL`, `intents` | Intent pipeline, intent model and audio volume |
| `mac` | `intents`, `play_mp3_cmdline`, `play_wav_cmdline` | Intent pipeline, intent model and the `afplay` audio player |
| `rpi3` | `PHAL`, `gui`, `intents` | Intent pipeline without an intent classifier, no GUI messages |
| `rpi4` | `PHAL`, `intents` | Intent pipeline, intent model and audio volume |
| `rpi5` | `PHAL`, `intents` | Intent pipeline, intent model and audio volume |
| `termux` | `PHAL`, `gui`, `listener`, `play_mp3_cmdline`, `play_wav_cmdline` | Android audio, no GUI messages |

A platform preset with an intent pipeline replaces the whole pipeline list.

## Languages

A language preset sets the words that end sleep mode (`wake_up`) and recording mode (`stop_recording`). It does not change the main wake word. Some presets also set units, time and date formats or an intent model.

The command picks the file whose language tag is closest to your code, and letter case does not matter. For example, `an-ES` takes the `arg` files, `eu-ES` takes `eus` and `ar-SA` takes `arb`. A language with no file of its own can take the file of a near variant. For example, `pt-AO` takes the `pt-PT` language preset.

In the table, `yes` means that a preset file exists. `-` means that the language has no file of its own in that column. The GPU presets of `as-IN` and `ga-IE` name models that cannot serve these languages. See [issue #377](https://github.com/OpenVoiceOS/ovos-config/issues/377). The offline STT presets of these languages name the same models.

| Language | Base | Online STT | Offline STT | GPU | Browser | Offline voice | Online voice |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `pt-PT` | yes | yes | yes | yes | - | female, male | female, male |
| `pt-BR` | yes | - | - | yes | - | female, male | female, male |
| `es-CO` | - | - | - | - | - | - | - |
| `fr-FR` | yes | yes | yes | yes | yes | female, male | female, male |
| `it-IT` | yes | yes | yes | yes | yes | female, male | female, male |
| `de-DE` | yes | yes | yes | yes | yes | female, male | female, male |
| `nl-NL` | yes | yes | yes | yes | - | female, male | female, male |
| `da-DK` | yes | yes | yes | yes | yes | male | male |
| `kab` | yes | - | yes | yes | - | male | - |
| `hi-IN` | yes | - | yes | yes | - | female, male | - |
| `bn-IN` | - | - | yes | yes | - | male | - |
| `mwr` | - | - | - | - | - | - | - |
| `arb` | yes | - | yes | - | - | female, male | - |
| `arg` | yes | - | - | - | - | female, male | - |
| `as-IN` | - | - | yes | yes | - | male | - |
| `ast` | yes | - | - | - | - | female, male | - |
| `az-AZ` | yes | - | - | - | - | - | - |
| `be-BY` | - | - | yes | yes | - | - | - |
| `bg-BG` | yes | - | - | - | - | - | - |
| `brx-IN` | - | - | yes | yes | - | - | - |
| `ca-ES` | yes | yes | yes | yes | yes | female, male | female, male |
| `ca-ba` | - | - | - | - | - | female, male | female, male |
| `ca-nw` | - | - | - | - | - | female, male | female, male |
| `ca-va` | - | - | - | - | - | female, male | female, male |
| `cs-CZ` | yes | - | - | - | - | - | - |
| `doi-IN` | - | - | yes | yes | - | - | - |
| `el-GR` | yes | - | - | - | - | - | - |
| `en-AU` | yes | - | - | - | - | - | - |
| `en-GB` | yes | - | - | - | - | female, male | female, male |
| `en-US` | yes | yes | yes | yes | yes | female, male | female, male |
| `eo` | - | - | yes | yes | - | - | - |
| `es-ES` | yes | yes | yes | yes | yes | female, male | female, male |
| `es-MX` | - | - | - | - | - | - | female |
| `es-US` | - | - | - | - | - | - | female |
| `et-EE` | yes | - | yes | yes | - | - | - |
| `eus` | yes | yes | yes | yes | - | female, male | - |
| `fa-IR` | yes | - | yes | yes | - | female, male | - |
| `fi-FI` | yes | - | - | - | - | - | - |
| `fo-FO` | - | - | yes | - | - | - | - |
| `fon-BJ` | - | - | yes | yes | - | male | - |
| `fy-NL` | - | - | - | - | - | female, male | - |
| `ga-IE` | - | - | yes | yes | - | - | - |
| `gl-ES` | yes | yes | yes | yes | - | female, male | female |
| `gu-IN` | - | - | yes | yes | - | male | - |
| `he-IL` | yes | - | - | - | - | - | - |
| `hr-HR` | yes | - | yes | yes | - | - | - |
| `ht-HT` | - | - | yes | yes | - | male | - |
| `hu-HU` | yes | - | - | - | - | - | - |
| `hy-AM` | - | - | yes | - | - | - | - |
| `id-ID` | yes | - | - | - | - | - | - |
| `is-IS` | - | - | yes | - | - | - | - |
| `ja-JP` | yes | - | yes | yes | - | female, male | - |
| `ka-GE` | - | - | yes | - | - | - | - |
| `kk-KZ` | - | - | yes | - | - | - | - |
| `kn-IN` | - | - | yes | yes | - | male | - |
| `ko-KR` | yes | - | yes | - | - | - | - |
| `kok-IN` | - | - | yes | yes | - | - | - |
| `kpo-TG` | - | - | yes | yes | - | - | - |
| `ks-IN` | - | - | yes | yes | - | - | - |
| `lt-LT` | yes | - | - | - | - | - | - |
| `lv-LV` | yes | - | - | - | - | - | - |
| `mai-IN` | - | - | yes | yes | - | male | - |
| `mg-MG` | - | - | yes | yes | - | male | - |
| `ml-IN` | - | - | yes | yes | - | male | - |
| `mni-IN` | - | - | yes | yes | - | - | - |
| `mr-IN` | - | - | yes | yes | - | male | - |
| `ms-MY` | yes | - | - | - | - | - | - |
| `mt-MT` | - | - | yes | - | - | - | - |
| `ne-NP` | - | - | yes | yes | - | - | - |
| `ngl-MZ` | - | - | yes | yes | - | male | - |
| `no-NO` | yes | - | - | - | - | - | - |
| `oci` | yes | - | - | - | - | female, male | - |
| `or-IN` | - | - | yes | yes | - | - | - |
| `pa-IN` | - | - | yes | yes | - | male | - |
| `pl-PL` | yes | - | yes | yes | - | female, male | - |
| `ro-RO` | yes | - | - | - | - | - | - |
| `ru-RU` | yes | - | yes | yes | - | female, male | - |
| `rw-RW` | - | - | yes | yes | - | male | - |
| `sa-IN` | - | - | yes | yes | - | - | - |
| `sat-IN` | - | - | yes | yes | - | - | - |
| `sd-IN` | - | - | yes | yes | - | - | - |
| `sk-SK` | yes | - | - | - | - | - | - |
| `sl-SI` | yes | - | yes | yes | - | female | - |
| `sn-ZW` | - | - | yes | yes | - | male | - |
| `st-ZA` | - | - | yes | yes | - | - | - |
| `sv-SE` | yes | - | - | - | - | - | - |
| `sw-TZ` | yes | - | - | - | - | - | - |
| `ta-IN` | - | - | yes | yes | - | male | - |
| `te-IN` | - | - | yes | yes | - | male | - |
| `th-TH` | yes | - | - | - | - | - | - |
| `tig-ER` | - | - | yes | yes | - | - | - |
| `tl-PH` | - | - | yes | yes | - | male | - |
| `tn-ZA` | - | - | yes | yes | - | - | - |
| `tr-TR` | yes | - | - | - | - | - | - |
| `uk-UA` | yes | - | yes | - | - | - | - |
| `umb-AO` | - | - | yes | yes | - | - | - |
| `ur-PK` | - | - | yes | yes | - | male | - |
| `uz-UZ` | - | - | yes | yes | - | - | - |
| `vai-LR` | - | - | yes | yes | - | - | - |
| `vi-VN` | yes | - | yes | yes | - | male | - |
| `zh-CN` | yes | - | yes | - | - | - | - |

---
[← Command line](cli.md) · [Home](index.md) · [Next →](python.md)
