# ovos-config

`ovos-config` ships the default `mycroft.conf`, merges it with the configuration files of a device and gives the `ovos-config` command. Other OpenVoiceOS packages read their settings through it.

## Map

| Path | Holds |
| :--- | :--- |
| `ovos_config/config.py` | `Configuration`, the merge, bus handlers, `update_assistant_config` |
| `ovos_config/models.py` | `LocalConf` and one class for each layer |
| `ovos_config/locations.py`, `meta.py` | File paths and the environment variables that change them |
| `ovos_config/__main__.py` | The `ovos-config` command |
| `ovos_config/utils.py` | `find_recommends_file` and helpers |
| `ovos_config/mycroft.conf` | The default settings |
| `ovos_config/recommends/` | Presets that `autoconfigure` merges, by part and by language tag |
| `ovos_config/version.py` | Version, which CI writes |
| `test/unittests/` | The tests |
| `docs/` | The pages, with `check_examples.py` |

## Commands

```bash
uv venv
uv pip install --python .venv/bin/python --prerelease=allow -e ".[test]"
.venv/bin/python -m pytest test/unittests   # as .github/workflows/build-tests.yml
uvx ruff@0.15.22 check .                    # as .github/workflows/lint.yml
python3 docs/check_examples.py              # compares the pages with the code
```

## Rules that tests or workflows enforce

- `test/conftest.py` moves `HOME` and the XDG folders to a scratch folder before the first import of `ovos_config`. A pytest plugin that imports it earlier stops the run. For ovoscope, add `-p no:ovoscope`.
- A test run leaves the user configuration as it is (`test_user_config_untouched.py`).
- The `python-dateutil` requirement accepts each version from 2.1 up (`test_dependencies.py`).
- The default pipeline has `ovos-padatious-pipeline-plugin-medium` after `-high`, and so does each platform preset with `-high` (`test_default_pipeline.py`).
- `mycroft.conf` has no active `intents.ovos_m2v_pipeline` block (`test_m2v_pipeline_defaults.py`).
- Each file in `recommends/` resolves to itself by its own tag (`test_recommends_files.py`).
- `.github/workflows/conventional-label.yaml` labels a pull request from its conventional title.

## Conventions

- Open a draft pull request against `dev`. A merge to `dev` publishes an alpha.
- Use a conventional title. Use `feat:` only for a change that a user can see.
- A pull request or an issue that an agent writes starts with a disclosure. It names the model and says that no human reviewed the text.
- A change of a default in `mycroft.conf` affects each installation. Get the approval of a maintainer, and do not put it in a `fix:`.
- Use `uv`, not `pip`. Give a dependency a floor such as `>=1.2.0a1`, and never install it from git.
- A regression test fails without the fix and passes with it.
- Do not edit `ovos_config/version.py`.
- Do not copy a whole section of `mycroft.conf` into a preset in `recommends/`. A preset can repeat a default value, so that a change of language replaces the earlier value.
- A preset keeps the key of the role for a wake word, such as `wake_up` or `stop_recording`. A change of language then replaces the entry. For this reason, the English presets repeat the default `wake_up` and `stop_recording` entries.
- A behaviour change goes into `docs/prerelease-quirks.md` and the page for its topic.
