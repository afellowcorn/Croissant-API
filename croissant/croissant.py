import os
import sys

import functools
import inspect
import ujson
from importlib.abc import MetaPathFinder, Loader
from importlib.util import spec_from_file_location, module_from_spec
from typing import Any, Callable, Dict, List, Optional, TypeVar, Union

from croissant.mod import Mod
from croissant.resources import copy_files, _load_resources, _save_resources

T = TypeVar("T")


class Croissant:
    mod_list: Dict[str, Mod] = {}
    enabled_mods: List = []
    _prev_mod_list: Dict[str, bool] = {}
    _temp_resources: Dict[str, Dict] = {}
    _patches: Dict[str, Dict[str, List[Callable]]] = {
        "prefix": {},
        "postfix": {},
        "replace": {},
    }
    _patched_modules = set()

    print(f"\033[1m[Croissant]\033[0m Initialized")

    @classmethod
    def load_mods(cls) -> None:
        """Handles all actions done on loading mods."""
        if not cls.mod_list:
            cls._load_mod_list()

        for folder in os.listdir("mods"):
            if folder == "template":
                continue

            mod_id = None
            mod_info = None
            enabled = False

            try:
                with open(f"mods/{folder}/mod_info.json", "r") as read_file:
                    mod_info = ujson.loads(read_file.read())
                mod_id = mod_info["mod_id"]

                # Handle previous settings
                if mod_id in cls._prev_mod_list:
                    enabled = cls._prev_mod_list[mod_id]

                cls.mod_list.update(
                    {mod_id: Mod(folder=folder, enabled=enabled, mod_info=mod_info)}
                )

                if mod_id not in cls.enabled_mods and enabled:
                    cls.enabled_mods.append(mod_info["mod_id"])

            except:
                print(
                    f"\033[1m[Croissant]\033[0m ERROR: {folder} does not have a mod_info.json"
                )

        cls.run_mods()

        print(f"\033[1m[Croissant]\033[0m Mod loading complete")
        cls._prev_mod_list.clear()
        cls._save_mod_list()

    # UTILITY ------------

    @classmethod
    def get_mod_obj(mod) -> Mod:
        """Returns a Mod class object for the given mod id."""
        return cls.mod_list.get(mod)

    @classmethod
    def get_dep_mod_obj(mod) -> dict[str, Mod]:
        """Returns a dict of Mod class objects for all of a mod's dependencies."""
        dep_objects = {}
        dependencies = get_dep(mod)
        for dependency in dependencies:
            dep_objects[dependency] = cls.mod_list.get(dependency)
        return dep_objects

    @classmethod
    def get_dep(mod) -> list[str]:
        """Returns a list of a mod's dependencies."""
        if isinstance(mod, Mod):
            dependencies = mod.dependency_id
        else:
            dependencies = cls.mod_list.get(mod).dependency_id
        return dependencies

    @classmethod
    def get_missing_dep(mod) -> list[str]:
        """Returns a list of a mod's missing dependencies."""
        missing_dep = []
        dependencies = get_dep(mod)

        for dependency in dependencies:
            if not getattr(cls.mod_list.get(dependency), "enabled"):
                missing_dep.append(dependency)
        return missing_dep

    @classmethod
    def get_ver_from_id(mod) -> str:
        """Returns a version string from a mod id."""
        return getattr(cls.mod_list.get(mod), "version")

    # FUNCTION ------------

    @classmethod
    def run_mods(cls) -> None:
        """Handles running mods main.py and loading their resources."""
        cls.delete_resources()
        for mod in cls.enabled_mods:
            cls.mod_list[mod].call_ready()
            cls.load_resources(mod)
            cls.save_resources()

    @classmethod
    def delete_resources(cls) -> None:
        """Deletes all resources."""
        for root, dirs, files in os.walk("croissant/resources", topdown=False):
            for name in files:
                os.remove(os.path.join(root, name))
            for name in dirs:
                os.rmdir(os.path.join(root, name))

    @classmethod
    def load_resources(cls, mod_id) -> None:
        """Loads mod resources."""
        cls._temp_resources = _load_resources(cls.mod_list, cls._temp_resources, mod_id)
        copy_files("sprites/dicts/pelt_recipes")

    @classmethod
    def save_resources(cls) -> None:
        """Saves resources and clears _temp_resources."""
        _save_resources(cls._temp_resources)
        cls._temp_resources.clear()

    @classmethod
    def _load_mod_list(cls) -> None:
        """Loads mod list."""
        cls.mod_list.clear()
        cls.enabled_mods.clear()
        if os.path.exists("croissant/mod_list.json"):
            with open("croissant/mod_list.json", "r") as read_file:
                data = ujson.loads(read_file.read())

                for mod_id in data:
                    cls._prev_mod_list[mod_id] = data[mod_id]

    @classmethod
    def _update_mod_list(cls, mod, enable=True) -> None:
        if enable and mod not in cls.enabled_mods:
            cls.enabled_mods.append(mod)
        elif not enable and mod in cls.enabled_mods:
            cls.enabled_mods.remove(mod)
        cls.mod_list[mod].enabled = enable

    @classmethod
    def _save_mod_list(cls) -> None:
        mods = {}

        for mod in cls.enabled_mods:
            mods.update({mod: cls.mod_list[mod].enabled})

        for mod in cls.mod_list:
            if mod not in cls.enabled_mods:
                mods.update({mod: cls.mod_list[mod].enabled})

        with open("croissant/mod_list.json", "w") as file:
            data = ujson.dumps(mods, indent=4)
            file.write(data)
