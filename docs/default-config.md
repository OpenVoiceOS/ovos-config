# Default settings
<!-- agent-hint
covers: the main keys of the shipped mycroft.conf, their default values, the default wake words and the default intent pipeline
source: ovos_config/mycroft.conf
generated: no
verify: python3 docs/check_examples.py
see: config-stack.md, autoconfigure.md
-->

This page lists the settings that you change most often, with the value of the default file. The [default file](../ovos_config/mycroft.conf) holds every key with its comments.

A dot separates the levels of a key. `tts.module` is the key `module` in the section `tts`.

## Language, units and formats

| Key | Default | Meaning |
| :--- | :--- | :--- |
| `lang` | `"en-US"` | Main language, as a BCP-47 tag |
| `secondary_langs` | `[]` | More languages whose resource files are loaded |
| `system_unit` | `"metric"` | `metric` or `imperial` |
| `temperature_unit` | `"celsius"` | `celsius` or `fahrenheit` |
| `windspeed_unit` | `"m/s"` | `km/h`, `m/s`, `mph` or `kn` |
| `precipitation_unit` | `"mm"` | `mm` or `inch` |
| `time_format` | `"half"` | `half` is a 12-hour clock, `full` is a 24-hour clock |
| `spoken_time_format` | `"full"` | The same choice for spoken time |
| `date_format` | `"MDY"` | `MDY` or `DMY` |
| `location.timezone.code` | `"America/Chicago"` | Time zone of the device |

## Speech engines and audio

| Key | Default | Meaning |
| :--- | :--- | :--- |
| `stt.module` | `"ovos-stt-plugin-server"` | Speech-to-text plugin |
| `stt.fallback_module` | `""` | Second speech-to-text plugin, used when the first fails |
| `tts.module` | `"ovos-tts-plugin-server"` | Text-to-speech plugin |
| `tts.fallback_module` | `""` | Second text-to-speech plugin |
| `language.detection_module` | `"ovos-lang-detector-plugin-server"` | Language detection plugin |
| `language.translation_module` | `"ovos-translate-plugin-server"` | Translation plugin |
| `Audio.default-backend` | `"mpv"` | Player of the legacy audio service |
| `confirm_listening` | `true` | Play a sound when the device starts to listen |

The default speech engines send audio and text to public servers. [Autoconfigure](autoconfigure.md) can set offline engines.

## Listener

| Key | Default | Meaning |
| :--- | :--- | :--- |
| `listener.microphone.module` | `"ovos-microphone-plugin-alsa"` | Microphone plugin |
| `listener.VAD.module` | `"ovos-vad-plugin-silero"` | Voice activity detection plugin |
| `listener.wake_word` | `"hey_mycroft"` | Name of the main wake word in `hotwords` |
| `listener.stand_up_word` | `"wake_up"` | Name of the word that ends sleep mode |
| `listener.sample_rate` | `16000` | Sample rate of the microphone audio |
| `listener.continuous_listen` | `false` | Listen without a wake word (experimental) |
| `listener.hybrid_listen` | `false` | Accept follow-up commands without a wake word (experimental) |

## Wake words

Each entry of `hotwords` can name a second entry in `fallback_ww`, which takes over when the first cannot load.

| Role | Entry | Plugin | Fallback entries, in order |
| :--- | :--- | :--- | :--- |
| start to listen | `hey_mycroft` | `ovos-ww-plugin-precise-onnx` | `hey_mycroft_wakehubert_streaming`, `hey_mycroft_wakehubert`, `hey_mycroft_vosk` |
| end sleep mode | `wake_up` | `ovos-ww-plugin-wakeforge` | `wake_up_vosk` |
| end recording mode | `stop_recording` | `ovos-ww-plugin-wakeforge-zeroshot` | `stop_recording_vosk` |

## Services and access

| Key | Default | Meaning |
| :--- | :--- | :--- |
| `websocket.host` | `"127.0.0.1"` | Address of the message bus |
| `websocket.port` | `8181` | Port of the message bus |
| `websocket.route` | `"/core"` | Path of the message bus |
| `gui_websocket.host` | `"127.0.0.1"` | Address of the GUI websocket |
| `gui_websocket.base_port` | `18181` | Port of the GUI websocket |
| `skills.blacklisted_skills` | `["skill-ovos-stop.openvoiceos"]` | Skills that do not load |
| `open_data.intent_urls` | `[]` | Servers that receive intent data, see [telemetry](cli.md#telemetry) |

A bus address of `0.0.0.0` opens the bus to the whole network.

## Intent pipeline

`intents.pipeline` is the order in which the intent stages get an utterance:

```text
ovos-stop-pipeline-plugin-high
ovos-converse-pipeline-plugin
ovos-ocp-pipeline-plugin-high
ovos-padatious-pipeline-plugin-high
ovos-adapt-pipeline-plugin-high
ovos-m2v-pipeline-high
ovos-ocp-pipeline-plugin-medium
ovos-fallback-pipeline-plugin-high
ovos-stop-pipeline-plugin-medium
ovos-padatious-pipeline-plugin-medium
ovos-adapt-pipeline-plugin-medium
ovos-fallback-pipeline-plugin-medium
ovos-fallback-pipeline-plugin-low
```

The names are stages of plugins that you install separately. `ovos-config` only holds the list.

---
[← Configuration files](config-stack.md) · [Home](index.md) · [Next →](cli.md)
