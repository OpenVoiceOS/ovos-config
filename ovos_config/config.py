# Copyright 2017 Mycroft AI Inc.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#    http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#
import json
import threading
import warnings
from collections import deque
from copy import deepcopy
from typing import Optional

from ovos_config.locations import get_xdg_config_locations
from ovos_config.models import LocalConf, DefaultConfig, DistributionConfig, SystemConfig, AssistantConfig, \
    UserConfig, MycroftDefaultConfig, OvosDistributionConfig, MycroftSystemConfig, MycroftUserConfig, RemoteConf
from ovos_config._deprecation import NEXT_MAJOR_VERSION

# sentinel to distinguish "not passed" from an explicit falsy value
_unset = object()

# a key that a nested write deleted, or that did not exist before the write
_absent = object()

from ovos_utils.file_utils import FileWatcher
from ovos_utils.json_helper import flattened_delete, merge_dict
from ovos_utils.log import LOG


class _ConfigurationMeta(type):
    """Invalidate the merged-config memo when a layer is swapped.

    Tests and embedders replace config layers by direct class-attribute
    assignment (``Configuration.default = LocalConf(...)``,
    ``Configuration.xdg_configs = [...]``) -- a mutation the method-level
    hooks cannot observe. Any class attribute assignment except the memo
    itself drops the memo; spurious invalidations (e.g. assigning ``bus``)
    just cost one rebuild on the next read.
    """

    def __setattr__(cls, name, value):
        super().__setattr__(name, value)
        if name not in ("_merged_cache", "_cache_generation"):
            super().__setattr__("_merged_cache", None)
            super().__setattr__("_cache_generation",
                                cls.__dict__.get("_cache_generation", 0) + 1)
        if name == "default":
            # nested writes belong to the layers that they were made on
            cls._nested_writes.clear()
            cls._handed_out.clear()


class Configuration(dict, metaclass=_ConfigurationMeta):
    """Namespace for operations on the configuration singleton."""
    __patch = LocalConf(None)  # Patch config that skills can update to override config
    bus = None
    default = DefaultConfig()
    distribution = DistributionConfig()
    system = SystemConfig()
    assistant = AssistantConfig()  # for runtime changes
    # This includes both the user config and
    # /etc/xdg/mycroft/mycroft.conf, in merge order: the user's own file is
    # last, so it wins over the system-wide XDG dirs
    xdg_configs = [LocalConf(p) for p in get_xdg_config_locations()]
    _watchdog = None
    _callbacks = []
    # Memoized result of load_all_configs() under default constraints.
    # Every mutation path (patch/setitem/update, reload, watchdog file
    # change, bus updates) funnels through methods of this
    # class, each of which calls _invalidate_cache() -- so a clean cache is
    # always current. Rebuilding the merge on EVERY key access costs ~75us
    # (dozens of merge_dict calls); constructing one ovos-bus-client Session
    # reads ~13 keys, i.e. ~1 ms of pure re-merging per session, on every
    # utterance, in every OVOS process. The config contract is read-only
    # outside the patch mechanisms (see pop()), which is what makes the
    # shared cached dict safe.
    _merged_cache = None
    # Bumped on every invalidation. An in-flight merge records the generation
    # BEFORE it reads the layers and publishes only if the generation is
    # unchanged -- a mutation that lands mid-merge would otherwise let the
    # finished (stale) merge repopulate the memo.
    _cache_generation = 0
    # A program may write into a nested value of a merged result. Such a write
    # is found when the next merge compares the last results with their clean
    # copies, and it is applied to that merge.
    _merge_lock = threading.RLock()
    _handed_out = deque(maxlen=3)  # (merged result, clean copy), oldest first
    _nested_writes = {}  # key path -> (value before the write, written value)
    _warned_paths = set()

    def __init__(self):
        super().__init__(**self.load_all_configs())

    @staticmethod
    def _invalidate_cache():
        """Drop the memoized merge; the next access rebuilds it."""
        Configuration._merged_cache = None
        Configuration._cache_generation += 1

    @staticmethod
    def _merged():
        """Identity accessor for the memo (internal dict-method fast path)."""
        return Configuration._merged_cache

    @staticmethod
    def _publish_cache(merged, generation):
        """Store a finished merge unless an invalidation landed mid-merge.

        A thread that merged against pre-mutation layer state must not
        repopulate the memo after the mutation cleared it: publish only if
        the generation recorded before the merge is still current. Refusing
        publication just costs the next reader one rebuild.
        """
        if generation == Configuration._cache_generation:
            Configuration._merged_cache = merged

    # dict methods
    def __setitem__(self, key, value):
        Configuration.__patch[key] = value
        Configuration._invalidate_cache()
        super().__setitem__(key, value)
        # sync with other processes connected to bus
        if Configuration.bus:
            # imported from ovos_utils to allow FakeMessage if ovos-bus-client is missing
            from ovos_utils.fakebus import Message
            Configuration.bus.emit(Message("configuration.patch",
                                           {"config": {key: value}}))

    def __getitem__(self, item):
        super().update(Configuration._merged()
                       or Configuration.load_all_configs())
        return super().get(item)

    def __str__(self):
        super().update(Configuration._merged()
                       or Configuration.load_all_configs())
        try:
            return json.dumps(self, sort_keys=True)
        except:
            return super().__str__()

    def __dict__(self):
        super().update(Configuration._merged()
                       or Configuration.load_all_configs())
        return self

    def __repr__(self):
        return self.__str__()

    def __iter__(self):
        super().update(Configuration._merged()
                       or Configuration.load_all_configs())
        for k in super().__iter__():
            yield k

    def update(self, *args, **kwargs):
        Configuration.__patch.update(*args, **kwargs)
        Configuration._invalidate_cache()
        super().update(*args, **kwargs)

    def pop(self, key):
        # we can not pop the key because configs are read only
        # we could do it for __patch but that does not make sense
        # for the object as a whole which is
        # supposed to behave like a python dict
        self.__setitem__(key, None)

    def items(self):
        super().update(Configuration._merged()
                       or Configuration.load_all_configs())
        return super().items()

    def keys(self):
        super().update(Configuration._merged()
                       or Configuration.load_all_configs())
        return super().keys()

    def values(self):
        super().update(Configuration._merged()
                       or Configuration.load_all_configs())
        return super().values()

    # config methods
    @staticmethod
    def load_config_stack(configs=None, cache=_unset, remote=_unset):
        """Load a stack of config dicts into a single dict

        Args:
            configs (list): list of dicts to load
            cache (bool): DEPRECATED and ignored, kept for backwards compatibility
            remote (bool): DEPRECATED and ignored, kept for backwards compatibility.
                OVOS no longer supports remote config, so this is a no-op.
        Returns:
            (dict) merged dict of all configuration files
        """
        warnings.warn(
            f"load_config_stack has been deprecated, use load_all_configs instead. "
            f"will be removed in version {NEXT_MAJOR_VERSION}",
            DeprecationWarning,
            stacklevel=2,
        )
        if cache is not _unset:
            warnings.warn(
                f"the 'cache' argument is deprecated and ignored. "
                f"will be removed in version {NEXT_MAJOR_VERSION}",
                DeprecationWarning,
                stacklevel=2,
            )
        if remote is not _unset:
            warnings.warn(
                f"the 'remote' argument is deprecated and ignored, "
                f"OVOS no longer supports remote config. "
                f"will be removed in version {NEXT_MAJOR_VERSION}",
                DeprecationWarning,
                stacklevel=2,
            )
        if configs:
            return Configuration.filter_and_merge(configs)
        system_constraints = Configuration.get_system_constraints()
        return Configuration.load_all_configs(system_constraints)

    @staticmethod
    def reset():
        """
        Remove any configuration patches and reload configuration
        """
        Configuration.__patch = {}
        Configuration._invalidate_cache()
        Configuration.reload()

    @staticmethod
    def reload():
        """
        Reload all configuration files
        """
        # invalidate FIRST: if any layer reload below raises after another
        # already succeeded, a memo invalidated only afterwards would keep
        # describing the pre-reload layer state
        Configuration._invalidate_cache()
        Configuration.default.reload()
        Configuration.distribution.reload()
        Configuration.system.reload()
        Configuration.assistant.reload()
        for cfg in Configuration.xdg_configs:
            cfg.reload()
        Configuration._invalidate_cache()

    @staticmethod
    def get_system_constraints() -> dict:
        """
        Get Configuration constraints. Constraints must come from DISTRIBUTION or SYSTEM config.
        If not defined, then load the DEFAULT constraints.
        These settings can not be set anywhere else!
        @return: dict of system configuration constraints
        """

        return Configuration.distribution.get("system") or \
            Configuration.system.get("system") or \
            Configuration.default.get("system") or \
            {}

    @staticmethod
    def load_all_configs(system_constraints: Optional[dict] = None) -> dict:
        """
        Load the stack of config files into a single dict
        @param system_constraints: constraints to limit user config usage
        @return: merged dict of all configuration files
        """
        # Custom constraints bypass the cache entirely (both read and
        # write): the memo is only valid for the default-constraints stack.
        # The public API returns a top-level copy so a caller mutating the
        # result cannot poison the memo (nested values remain shared under
        # the documented read-only contract); the dict methods above use the
        # identity-returning _merged() internally.
        custom_constraints = system_constraints is not None
        if not custom_constraints:
            cached = Configuration._merged()
            if cached is not None:
                return dict(cached)

        with Configuration._merge_lock:
            paths = Configuration._collect_nested_writes()
            generation = Configuration._cache_generation

            # system administrators can define different constraints in how
            # configurations are loaded
            system_constraints = system_constraints or \
                                 Configuration.get_system_constraints()
            skip_user = system_constraints.get("disable_user_config", False)

            configs = [Configuration.default, Configuration.distribution, Configuration.system, Configuration.assistant]
            if not skip_user:
                configs += Configuration.xdg_configs

            # runtime patches by skills / bus events
            configs.append(Configuration.__patch)

            # Merge all configs into one
            merged = Configuration.filter_and_merge(
                configs, Configuration._nested_writes)
            Configuration._hand_out(merged)
            if not custom_constraints:
                Configuration._publish_cache(merged, generation)

            # another thread may have written while the layers were merged
            late = Configuration._collect_nested_writes()
            if late:
                Configuration._invalidate_cache()

        for path in paths + late:
            if path not in Configuration._warned_paths:
                Configuration._warned_paths.add(path)
                LOG.warning(
                    f"A program wrote into a nested value of Configuration(): "
                    f"{':'.join(map(str, path))}. Such a write is lost from "
                    f"version {NEXT_MAJOR_VERSION} on. Write the whole section "
                    f"instead: config['{path[0]}'] = "
                    f"{{**config['{path[0]}'], ...}}")
        # the published memo must never be handed to a caller that could
        # mutate it
        return dict(merged)

    @staticmethod
    def _hand_out(merged: dict) -> None:
        """Remember a merged result, to find later writes into it.

        A section that did not change stays the same object, so a program that
        holds it still writes into the current result.
        """
        handed_out = Configuration._handed_out
        last, last_clean = handed_out[-1] if handed_out else ({}, {})
        clean = {}
        changed = len(merged) != len(last_clean)
        for key, value in merged.items():
            if key in last and last_clean.get(key, _absent) == value:
                merged[key], clean[key] = last[key], last_clean[key]
            else:
                clean[key] = _copy_containers(value)
                changed = True
        if not changed:
            handed_out.pop()
        handed_out.append((merged, clean))

    @staticmethod
    def _collect_nested_writes() -> list:
        """Move new writes into merged results to ``_nested_writes``.

        Returns:
            the key paths of the new writes
        """
        writes = Configuration._nested_writes
        paths = []
        for merged, clean in list(Configuration._handed_out):
            if merged == clean:
                continue
            for path, old, new in list(_differences(merged, clean)):
                new = _copy_containers(new)
                known_old, known_new = writes.get(path, (_absent, _absent))
                if path in writes and known_new == old:
                    old = known_old
                writes[path] = (old, new)
                for other in list(writes):
                    if len(other) > len(path) and other[:len(path)] == path:
                        del writes[other]
                _write_key(_section_at(clean, path), path[-1], new)
                paths.append(path)
        return paths

    @staticmethod
    def filter_and_merge(configs, nested_writes: Optional[dict] = None) -> dict:
        """
        Build and return a configuration dict based on configuration files
        @param configs: List of Configuration objects to load
        @param nested_writes: writes of programs into earlier results
        @return: dict Configuration, built from `configs`
        """
        # ensure type
        for index, item in enumerate(configs):
            if isinstance(item, str):
                configs[index] = LocalConf(item)
            elif not isinstance(item, LocalConf):
                configs[index] = LocalConf(None)
                configs[index].merge(item)

        # system administrators can define different constraints in how
        # configurations are loaded
        system_conf = Configuration.get_system_constraints()
        protected_keys = system_conf.get("protected_keys") or {}
        protected_user = protected_keys.get("user") or []
        protected_assistant = protected_keys.get("assistant") or []
        skip_user = system_conf.get("disable_user_config", False)

        # Merge all configs into one
        base = {}
        pending = [(path, old, new)
                   for path, (old, new) in list((nested_writes or {}).items())]
        for cfg in configs:
            # the assistant layer (runtime.conf) has its own protection list,
            # separate from "user": protected_keys.user / disable_user_config
            # no longer apply to it. everything else -- including the
            # distribution config and the runtime patch layer -- keeps being
            # classified as "user", as before.
            is_assistant = cfg.path == Configuration.assistant.path
            is_user = not is_assistant and (
                cfg.path is None or cfg.path not in [Configuration.default.path,
                                                     Configuration.system.path])
            if is_user and skip_user:
                continue
            protection = protected_assistant if is_assistant else \
                protected_user if is_user else []
            # merge a COPY: merge_dict puts nested values into base by
            # reference and writes later layers into them, and a protected key
            # is deleted here. Neither may change the layer object, or a later
            # cfg.store() would write that change to disk
            cfg = _copy_containers(dict(cfg))
            for key in protection:
                flattened_delete(cfg, key)
            merge_dict(base, cfg)
            # a nested write goes into the first layer that has its section,
            # so a value of a later layer wins over it
            pending = [write for write in pending
                       if not _apply_nested_write(base, *write)]
        return base

    @staticmethod
    def set_config_update_handlers(bus):
        """
        Setup websocket handlers to update config on emitted changes.
        @param bus: Message bus client instance
        """
        # remove any old event listeners
        Configuration.deregister_bus()

        # attach new bus and listeners
        Configuration.bus = bus
        bus.on("configuration.updated", Configuration.updated)
        bus.on("configuration.patch", Configuration.patch)
        bus.on("configuration.patch.clear", Configuration.patch_clear)
        bus.on("configuration.cache.clear", Configuration.clear_cache)

        Configuration.set_config_watcher()

    @staticmethod
    def set_config_watcher(callback: Optional[callable] = None):
        """
        Setup filewatcher to monitor for config file changes
        @param callback: optional method to call when configuration is changed
        """
        # register the callback before any filesystem I/O so other threads
        # observing Configuration._callbacks see it without racing
        if callback and callback not in Configuration._callbacks:
            Configuration._callbacks.append(callback)
        paths = [Configuration.distribution.path, Configuration.system.path, Configuration.assistant.path] + \
                [c.path for c in Configuration.xdg_configs]
        if not Configuration._watchdog:
            # Watch every configuration path, including the ones that do not
            # exist yet: a device that has never been configured has no user
            # config, and the first write to it is the one write it is certain
            # to make. FileWatcher watches the parent directory and filters by
            # name, and declines on its own when that directory is missing.
            Configuration._watchdog = FileWatcher(
                paths,
                Configuration._on_file_change
            )

    @staticmethod
    def _on_file_change(path: str):
        """
        Callback method for FileWatcher
        @param path: Configuration file path reporting a change
        """
        # reload updated config
        for cfg in Configuration.xdg_configs + [Configuration.distribution,
                                                Configuration.system,
                                                Configuration.assistant]:
            if cfg.path == path:
                old_cfg = hash(cfg)
                try:
                    cfg.reload()
                except Exception as e:
                    # Filewatcher only calls this on file close, so this
                    # is really an error
                    LOG.exception(f"Failed to load: {path}: {e}")

                new_cfg = hash(cfg)
                if old_cfg == new_cfg:
                    LOG.info(f"{path} unchanged")
                    return
                break
        else:
            LOG.debug(f"Ignoring non-config file change: {path}")
            return

        Configuration._invalidate_cache()
        LOG.info(f'{path} changed on disk')
        LOG.debug(f"Calling {len(Configuration._callbacks)} callbacks")
        for handler in Configuration._callbacks:
            try:
                handler()
            except:
                LOG.exception("Error in config update callback handler")

    @staticmethod
    def deregister_bus():
        """
        Remove messagebus handlers for configuration updates
        """
        if Configuration.bus:
            Configuration.bus.remove("configuration.updated",
                                     Configuration.updated)
            Configuration.bus.remove("configuration.patch",
                                     Configuration.patch)
            Configuration.bus.remove("configuration.patch.clear",
                                     Configuration.patch_clear)
            Configuration.bus.remove("configuration.cache.clear",
                                     Configuration.clear_cache)

    @staticmethod
    def updated(message):
        """Handler for configuration.updated,

        Triggers an update of cached config.
        """
        Configuration.reload()

    @staticmethod
    def patch(message):
        """Patch the volatile dict usable by skills

        Args:
            message: Messagebus message should contain a config
                     in the data payload.
        """
        config = message.data.get("config", {})
        for k, v in config.items():
            Configuration.__patch[k] = v
        Configuration._invalidate_cache()

    @staticmethod
    def patch_clear(message):
        """Clear the config patch space.

        Args:
            message: Messagebus message should contain a config
                     in the data payload.
        """
        Configuration.__patch = {}
        Configuration._invalidate_cache()

    # Backwards compat methods
    @staticmethod
    def clear_cache(message=None):
        """Drop the memoized merged config and reload from disk."""
        Configuration._invalidate_cache()
        Configuration.updated(message)


def _copy_containers(value):
    """Copy a value and every dict and list in it."""
    if isinstance(value, dict):
        # list(): another thread may write into value at the same time
        return {k: _copy_containers(v) if isinstance(v, (dict, list)) else v
                for k, v in list(value.items())}
    if isinstance(value, list):
        return [_copy_containers(v) if isinstance(v, (dict, list)) else v
                for v in value]
    return value


def _differences(live: dict, clean: dict, path: tuple = ()):
    """Yield (key path, clean value, live value) for each key that differs."""
    # list(): another thread may write into live at the same time
    items = list(live.items())
    for key, new in items:
        old = clean.get(key, _absent)
        if isinstance(new, dict) and isinstance(old, dict):
            yield from _differences(new, old, path + (key,))
        elif new is not old and new != old:
            yield path + (key,), old, new
    keys = {key for key, _ in items}
    for key, old in list(clean.items()):
        if key not in keys:
            yield path + (key,), old, _absent


def _section_at(base: dict, path: tuple) -> Optional[dict]:
    """The dict that holds the last key of a path, or None."""
    for key in path[:-1]:
        base = base.get(key)
        if not isinstance(base, dict):
            return None
    return base


def _write_key(section: dict, key, value) -> None:
    if value is _absent:
        section.pop(key, None)
    else:
        section[key] = _copy_containers(value)


def _apply_nested_write(base: dict, path: tuple, old, new) -> bool:
    """Apply a nested write to a merge. False if its section does not exist yet.

    When a config file has another value than before the write, the value of the
    file counts.
    """
    section = _section_at(base, path)
    if section is None:
        return False
    if isinstance(old, dict) or section.get(path[-1], _absent) == old:
        _write_key(section, path[-1], new)
    return True


def _has_flattened_key(d: dict, key: str, separator: str = ":") -> bool:
    """Check whether the "a:b:c" style nested key path used by
    flattened_delete is present in ``d``."""
    node = d
    for part in key.split(separator):
        if not isinstance(node, dict) or part not in node:
            return False
        node = node[part]
    return True


def update_assistant_config(config, bus=None):
    """updates the assistant config file (ASSISTANT_CONFIG / runtime.conf)
    with the contents of the provided dict"""
    protected = (Configuration.get_system_constraints()
                .get("protected_keys") or {}).get("assistant") or []
    if protected:
        stripped = [key for key in protected if _has_flattened_key(config, key)]
        if stripped:
            config = deepcopy(config)
            for key in stripped:
                flattened_delete(config, key)
            LOG.warning(f"refusing to let the assistant write protected "
                       f"config keys: {stripped}")
    # build a fresh instance loaded straight from disk instead of merging
    # into the long-lived Configuration.assistant singleton: another
    # process may have written (or removed) keys since this process last
    # touched the file, and merging into the stale in-memory copy would
    # both lose those writes and resurrect keys the other process deleted.
    conf = AssistantConfig()
    conf.merge(config)
    conf.store()
    # keep the singleton coherent with what is now on disk
    Configuration.assistant.clear()
    Configuration.assistant.update(conf)
    Configuration.assistant._last_loaded = conf._last_loaded
    Configuration._invalidate_cache()
    if bus:  # inform all Configuration objects connected to the bus
        # imported from ovos_utils to allow FakeMessage if ovos-bus-client is missing
        from ovos_utils.fakebus import Message
        bus.emit(Message("configuration.patch", {"config": config}))
    return conf


def read_mycroft_config():
    """ returns a stateless dict with the loaded configuration """
    warnings.warn(
        f"read_mycroft_config has been deprecated, use 'Configuration()' directly. "
        f"will be removed in version {NEXT_MAJOR_VERSION}",
        DeprecationWarning,
        stacklevel=2,
    )
    return dict(Configuration())


def update_mycroft_config(config, path=None, bus=None):
    """ updates user config file with the contents of provided dict
    if a path is provided that location will be used instead of UserConfig"""
    warnings.warn(
        f"update_mycroft_config has been deprecated, use 'update_assistant_config' instead. "
        f"will be removed in version {NEXT_MAJOR_VERSION}",
        DeprecationWarning,
        stacklevel=2,
    )
    if path is None:
        conf = UserConfig()
    else:
        conf = LocalConf(path)
    conf.merge(config)
    conf.store()
    if bus:  # inform all Configuration objects connected to the bus
        # imported from ovos_utils to allow FakeMessage if ovos-bus-client is missing
        from ovos_utils.fakebus import Message
        bus.emit(Message("configuration.patch", {"config": config}))
    return conf
