import os
import json
import shutil
import sys
import time
from itertools import chain
from typing import List, Dict, Any


def default_config_file() -> str:
    if getattr(sys, "frozen", False):
        executable_dir = os.path.dirname(os.path.abspath(sys.executable))
        return os.path.join(executable_dir, "config.json")
    return os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "config.json",
    )


CONFIG_FILE = default_config_file()
DEFAULT_FOLDER_HISTORY_LIMIT = 30
MAX_FOLDER_HISTORY_LIMIT = 10_000
DEFAULT_DISK_CACHE_MB = 1024
MIN_DISK_CACHE_MB = 64
MAX_DISK_CACHE_MB = 16384

UI_THEME_NAMES = (
    ("dark", "Dark"),
    ("medium_dark", "Medium Dark"),
    ("oled_black", "OLED Black"),
    ("midnight_slate", "Midnight Slate"),
    ("warm_charcoal", "Warm Charcoal"),
    ("forest", "Forest"),
    ("dusk_plum", "Dusk Plum"),
    ("light", "Light"),
    ("warm_paper", "Warm Paper"),
    ("cool_mist", "Cool Mist"),
)
VALID_UI_THEMES = frozenset(name for name, _ in UI_THEME_NAMES)

RESOURCE_PROFILES = {
    "conservative": {
        "thumbnail_workers": 2,
        "thumbnail_cache_mb": 512,
        "crop_prefetch_mb": 256,
        "crop_prefetch_workers": 1,
    },
    "balanced": {
        "thumbnail_workers": 4,
        "thumbnail_cache_mb": 2048,
        "crop_prefetch_mb": 512,
        "crop_prefetch_workers": 2,
    },
    "performance": {
        "thumbnail_workers": 8,
        "thumbnail_cache_mb": 5120,
        "crop_prefetch_mb": 1024,
        "crop_prefetch_workers": 2,
    },
}

ADJUSTMENT_LIMITS = {
    "Brightness": (-100, 100, 0),
    "Contrast": (-100, 100, 0),
    "Gamma": (10, 300, 100),
    "Exposure": (-300, 300, 0),
    "Sharpness": (-100, 100, 0),
    "Temperature": (-100, 100, 0),
    "Tint": (-100, 100, 0),
    "Hue": (-180, 180, 0),
    "Saturation": (-100, 100, 0),
    "Red": (-100, 100, 0),
    "Green": (-100, 100, 0),
    "Blue": (-100, 100, 0),
    "Shadows": (-100, 100, 0),
    "Highlights": (-100, 100, 0),
}
ADJUSTMENT_TOGGLE_NAMES = (
    "Grayscale",
    "Invert",
    "Auto Contrast",
    "Equalize",
)
ADJUSTMENT_NAMES = tuple(ADJUSTMENT_LIMITS)

def load_config() -> Dict[str, Any]:
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"recent_folders": []}

def save_config(config: Dict[str, Any]):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=4)


def get_image_settings():
    config = load_config()
    limit = config.get("max_decoded_image_mb", 1024)
    if type(limit) is not int or not 64 <= limit <= 65536:
        limit = 1024
    smooth = config.get("smooth_downscaling", True)
    return {
        "max_decoded_image_mb": limit,
        "smooth_downscaling": smooth if type(smooth) is bool else True,
    }


def get_disable_f1_shortcut():
    return load_config().get("disable_f1_shortcut", False) is True


def set_disable_f1_shortcut(disabled):
    config = load_config()
    config["disable_f1_shortcut"] = bool(disabled)
    save_config(config)


def set_image_settings(max_decoded_image_mb, smooth_downscaling):
    config = load_config()
    config["max_decoded_image_mb"] = max_decoded_image_mb
    config["smooth_downscaling"] = smooth_downscaling
    save_config(config)


def get_viewer_default_mode():
    value = load_config().get("viewer_default_mode", "fullscreen")
    return value if value in ("fullscreen", "windowed", "last_used") else "fullscreen"


def set_viewer_default_mode(mode):
    config = load_config()
    config["viewer_default_mode"] = mode if mode in ("fullscreen", "windowed", "last_used") else "fullscreen"
    save_config(config)


VIEWER_ZOOM_OPTIONS = (
    ("fit", "Fit image to window"),
    ("original", "Original size (100%)"),
    ("fit_small", "Fit smaller images only"),
    ("fit_large", "Fit larger images only"),
)


def _viewer_zoom(value):
    return next((key for key, _ in VIEWER_ZOOM_OPTIONS if key == value), "fit")


def get_viewer_default_zoom():
    return _viewer_zoom(load_config().get("viewer_default_zoom"))


def set_viewer_default_zoom(mode):
    config = load_config()
    config["viewer_default_zoom"] = _viewer_zoom(mode)
    save_config(config)


def get_viewer_state():
    state = load_config().get("viewer_state", {})
    if not isinstance(state, dict):
        state = {}
    geometry = state.get("geometry")
    if not (isinstance(geometry, list) and len(geometry) == 4
            and all(type(value) is int and abs(value) <= 100000 for value in geometry)
            and geometry[2] > 0 and geometry[3] > 0):
        geometry = None
    return {
        "mode": "windowed" if state.get("mode") == "windowed" else "fullscreen",
        "geometry": geometry,
        "maximized": state.get("maximized", True) is not False,
        "screen": state.get("screen", "") if isinstance(state.get("screen", ""), str) else "",
        "last_screen": state.get("last_screen", "") if isinstance(state.get("last_screen", ""), str) else "",
    }


def set_viewer_state(state):
    config = load_config()
    config["viewer_state"] = dict(state)
    save_config(config)

def normalize_folder_path(folder_path: str) -> str:
    if not isinstance(folder_path, str) or not folder_path.strip():
        return ""
    return os.path.normpath(os.path.abspath(os.path.expanduser(folder_path.strip())))

def _history_limit(value):
    if type(value) is int and 1 <= value <= MAX_FOLDER_HISTORY_LIMIT:
        return value
    return DEFAULT_FOLDER_HISTORY_LIMIT

def get_folder_history_limits() -> tuple[int, int]:
    config = load_config()
    return (_history_limit(config.get("address_folders_limit")),
            _history_limit(config.get("recent_folders_limit")))

def _folder_history(config, key, newest=()) -> List[str]:
    limit = _history_limit(config.get(f"{key}_limit"))
    stored = config.get(key)
    folders = stored if isinstance(stored, list) else []
    normalized = []
    seen = set()
    for folder_path in chain(newest, folders):
        path = normalize_folder_path(folder_path)
        path_key = os.path.normcase(path)
        if path and path_key not in seen:
            normalized.append(path)
            seen.add(path_key)
            if len(normalized) == limit:
                break
    return normalized

def set_folder_history_limits(visited: int, destinations: int):
    config = load_config()
    for key, limit in (("address_folders", visited), ("recent_folders", destinations)):
        setting = f"{key}_limit"
        old_limit = _history_limit(config.get(setting))
        config[setting] = _history_limit(limit)
        if config[setting] != old_limit:
            config[key] = _folder_history(config, key)
    save_config(config)

def _add_history_folder(key, folder_path):
    folder_path = normalize_folder_path(folder_path)
    if not folder_path:
        return []
    config = load_config()
    config[key] = _folder_history(config, key, (folder_path,))
    save_config(config)
    return config[key]

def add_recent_folder(folder_path: str):
    _add_history_folder("recent_folders", folder_path)

def get_recent_folders() -> List[str]:
    return _folder_history(load_config(), "recent_folders")

def add_address_folder(folder_path: str):
    return _add_history_folder("address_folders", folder_path)

def get_address_folders() -> List[str]:
    return _folder_history(load_config(), "address_folders")

def add_favorite_folder(folder_path: str):
    config = load_config()
    folder_path = os.path.abspath(folder_path)
    favorites = config.get("favorite_folders", [])
    favorites = [path for path in favorites if _favorite_key(path) != _favorite_key(folder_path)]
    favorites.append(folder_path)
    config["favorite_folders"] = favorites
    save_config(config)

def _favorite_key(folder_path: str) -> str:
    return os.path.normcase(os.path.abspath(folder_path))

def quick_access_folders():
    home = os.path.expanduser("~")
    return {name: os.path.join(home, name)
            for name in ("Desktop", "Documents", "Downloads", "Pictures", "Videos")}

def set_favorite_display_name(folder_path: str, display_name: str):
    config = load_config()
    names = config.get("favorite_display_names", {})
    key = _favorite_key(folder_path)
    display_name = (display_name or "").strip()
    if display_name:
        names[key] = display_name
    else:
        names.pop(key, None)
    config["favorite_display_names"] = names
    save_config(config)

def get_favorite_display_name(folder_path: str) -> str:
    names = load_config().get("favorite_display_names", {})
    return names.get(_favorite_key(folder_path), "")

def set_favorite_sort_setting(folder_path: str, sort_key: str, reverse: bool):
    if sort_key not in ("name", "date", "size", "type"):
        return
    config = load_config()
    key = _favorite_key(folder_path)
    shortcuts = [*config.get("favorite_folders", []), *quick_access_folders().values()]
    if not any(_favorite_key(path) == key for path in shortcuts):
        return
    settings = config.get("favorite_sort_settings", {})
    settings[key] = {"key": sort_key, "reverse": bool(reverse)}
    config["favorite_sort_settings"] = settings
    save_config(config)

def get_favorite_sort_setting(folder_path: str):
    setting = load_config().get("favorite_sort_settings", {}).get(
        _favorite_key(folder_path)
    )
    if not isinstance(setting, dict):
        return None
    sort_key = setting.get("key")
    if sort_key not in ("name", "date", "size", "type"):
        return None
    return sort_key, bool(setting.get("reverse", False))

def remove_favorite_folder(folder_path: str):
    config = load_config()
    folder_path = os.path.abspath(folder_path)
    config["favorite_folders"] = [
        path for path in config.get("favorite_folders", [])
        if _favorite_key(path) != _favorite_key(folder_path)
    ]
    names = config.get("favorite_display_names", {})
    names.pop(_favorite_key(folder_path), None)
    config["favorite_display_names"] = names
    key = _favorite_key(folder_path)
    if not any(_favorite_key(path) == key for path in quick_access_folders().values()):
        config.get("favorite_sort_settings", {}).pop(key, None)
    save_config(config)

def get_favorite_folders() -> List[str]:
    return load_config().get("favorite_folders", [])

def set_last_folder(folder_path: str):
    config = load_config()
    config["last_folder"] = normalize_folder_path(folder_path)
    save_config(config)

def get_last_folder() -> str:
    return load_config().get("last_folder", "")

def set_thumbnail_size(size: int):
    config = load_config()
    config["thumbnail_size"] = size
    save_config(config)

def get_thumbnail_size() -> int:
    return load_config().get("thumbnail_size", 200)

def get_gif_playback_settings() -> tuple[bool, bool]:
    config = load_config()
    return config.get("animate_gifs") is True, config.get("gif_only_in_preview") is True

def set_gif_playback_settings(animate_gifs: bool, only_in_preview: bool):
    config = load_config()
    config["animate_gifs"] = animate_gifs
    config["gif_only_in_preview"] = only_in_preview
    save_config(config)

def get_ui_theme() -> str:
    theme = load_config().get("ui_theme", "dark")
    return theme if theme in VALID_UI_THEMES else "dark"

def set_ui_theme(theme: str):
    config = load_config()
    config["ui_theme"] = theme if theme in VALID_UI_THEMES else "dark"
    save_config(config)

def default_disk_cache_dir() -> str:
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~\\AppData\\Local")
    else:
        base = os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache")
    return os.path.normpath(os.path.join(base, "A5ImageViewer"))

def resolve_disk_cache_dir(custom_dir: str = "") -> str:
    normalized = normalize_folder_path(custom_dir)
    if normalized:
        return normalized
    if os.path.normcase(os.path.abspath(CONFIG_FILE)) != os.path.normcase(
        os.path.abspath(default_config_file())
    ):
        return os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(CONFIG_FILE)), "cache"))
    return default_disk_cache_dir()

def get_disk_cache_settings() -> Dict[str, Any]:
    config = load_config()
    enabled = config.get("disk_cache_enabled", True)
    if type(enabled) is not bool:
        enabled = True
    max_mb = config.get("disk_cache_max_mb", DEFAULT_DISK_CACHE_MB)
    if type(max_mb) is not int or not (MIN_DISK_CACHE_MB <= max_mb <= MAX_DISK_CACHE_MB):
        max_mb = DEFAULT_DISK_CACHE_MB
    raw_dir = config.get("disk_cache_dir", "")
    custom_dir = normalize_folder_path(raw_dir) if isinstance(raw_dir, str) else ""
    return {
        "enabled": enabled,
        "max_mb": max_mb,
        "custom_dir": custom_dir,
        "effective_dir": resolve_disk_cache_dir(custom_dir),
    }

def set_disk_cache_settings(enabled: bool, max_mb: int, custom_dir: str = ""):
    config = load_config()
    config["disk_cache_enabled"] = bool(enabled)
    try:
        clamped_mb = max(MIN_DISK_CACHE_MB, min(MAX_DISK_CACHE_MB, int(max_mb)))
    except (TypeError, ValueError):
        clamped_mb = DEFAULT_DISK_CACHE_MB
    config["disk_cache_max_mb"] = clamped_mb
    config["disk_cache_dir"] = (
        normalize_folder_path(custom_dir) if isinstance(custom_dir, str) else ""
    )
    save_config(config)

def set_fullscreen_hud_visible(visible: bool):
    config = load_config()
    config["fullscreen_hud_visible"] = bool(visible)
    save_config(config)

def get_fullscreen_hud_visible() -> bool:
    return bool(load_config().get("fullscreen_hud_visible", True))

def set_slideshow_mode(mode: str):
    config = load_config()
    config["slideshow_mode"] = "random" if mode == "random" else "ordered"
    save_config(config)

def get_slideshow_mode() -> str:
    mode = load_config().get("slideshow_mode", "ordered")
    return "random" if mode == "random" else "ordered"

def set_startup_behavior(behavior: str):
    config = load_config()
    config["startup_behavior"] = behavior
    save_config(config)

def get_startup_behavior() -> str:
    return load_config().get("startup_behavior", "last_used")

def get_resource_settings() -> Dict[str, Any]:
    config = load_config()
    profile = config.get("resource_profile", "balanced")
    if profile not in (*RESOURCE_PROFILES.keys(), "custom"):
        profile = "balanced"
    custom_workers = max(1, min(8, int(config.get("custom_thumbnail_workers", 4))))
    custom_cache_mb = max(256, min(5120, int(config.get("custom_thumbnail_cache_mb", 2048))))
    custom_prefetch_mb = max(128, min(1024, int(config.get("custom_crop_prefetch_mb", 512))))

    if profile == "custom":
        requested_workers = custom_workers
        thumbnail_cache_mb = custom_cache_mb
        crop_prefetch_mb = custom_prefetch_mb
        crop_prefetch_workers = 1 if requested_workers <= 2 else 2
    else:
        preset = RESOURCE_PROFILES[profile]
        requested_workers = preset["thumbnail_workers"]
        thumbnail_cache_mb = preset["thumbnail_cache_mb"]
        crop_prefetch_mb = preset["crop_prefetch_mb"]
        crop_prefetch_workers = preset["crop_prefetch_workers"]

    logical_cpus = os.cpu_count() or 2
    effective_workers = min(requested_workers, max(1, logical_cpus - 2))
    return {
        "profile": profile,
        "thumbnail_workers": effective_workers,
        "requested_thumbnail_workers": requested_workers,
        "thumbnail_cache_mb": thumbnail_cache_mb,
        "crop_prefetch_mb": crop_prefetch_mb,
        "crop_prefetch_workers": crop_prefetch_workers,
        "custom_thumbnail_workers": custom_workers,
        "custom_thumbnail_cache_mb": custom_cache_mb,
        "custom_crop_prefetch_mb": custom_prefetch_mb,
    }

def set_resource_settings(profile: str, thumbnail_workers: int, thumbnail_cache_mb: int, crop_prefetch_mb: int):
    if profile not in (*RESOURCE_PROFILES.keys(), "custom"):
        profile = "balanced"
    config = load_config()
    config["resource_profile"] = profile
    config["custom_thumbnail_workers"] = max(1, min(8, int(thumbnail_workers)))
    config["custom_thumbnail_cache_mb"] = max(256, min(5120, int(thumbnail_cache_mb)))
    config["custom_crop_prefetch_mb"] = max(128, min(1024, int(crop_prefetch_mb)))
    save_config(config)

def set_format_quality(format_name: str, quality: int):
    config = load_config()
    key = f"quality_{format_name.lower()}"
    config[key] = quality
    save_config(config)

def get_format_quality(format_name: str) -> int:
    default_quality = 90
    key = f"quality_{format_name.lower()}"
    return load_config().get(key, default_quality)

def set_convert_appendix(appendix: str):
    config = load_config()
    config["convert_appendix"] = appendix
    save_config(config)

def get_convert_appendix() -> str:
    return load_config().get("convert_appendix", "_result")

def set_crop_ask_overwrite(enabled: bool):
    config = load_config()
    config["crop_ask_overwrite"] = bool(enabled)
    save_config(config)

def get_crop_ask_overwrite() -> bool:
    return load_config().get("crop_ask_overwrite", True)

def get_crop_auto_name_copies() -> bool:
    return bool(load_config().get("crop_auto_name_copies", False))

def set_crop_auto_name_copies(enabled: bool):
    config = load_config()
    config["crop_auto_name_copies"] = bool(enabled)
    save_config(config)

def get_crop_output_folder() -> str:
    folder = normalize_folder_path(load_config().get("crop_output_folder", ""))
    return folder if folder and os.path.isdir(folder) else ""

def set_crop_output_folder(folder: str):
    config = load_config()
    config["crop_output_folder"] = normalize_folder_path(folder)
    save_config(config)

def get_adjustment_settings():
    config = load_config()
    enabled = bool(config.get("remember_adjustments", False))
    stored = config.get("adjustment_values", {}) if enabled else {}
    values = {}
    for name, (minimum, maximum, default) in ADJUSTMENT_LIMITS.items():
        try:
            value = int(stored.get(name, default))
        except (TypeError, ValueError):
            value = default
        values[name] = max(minimum, min(maximum, value))
    for name in ADJUSTMENT_TOGGLE_NAMES:
        values[name] = bool(stored.get(name, False))
    return enabled, values

def get_adjust_auto_name_copies() -> bool:
    return bool(load_config().get("adjust_auto_name_copies", False))

def set_adjust_auto_name_copies(enabled: bool):
    config = load_config()
    config["adjust_auto_name_copies"] = bool(enabled)
    save_config(config)

def get_adjust_resampling() -> str:
    value = str(load_config().get("adjust_resampling", "auto")).lower()
    valid = {
        "auto", "lanczos", "lanczos_sharper", "bicubic",
        "bicubic_sharper", "bilinear", "hamming", "nearest", "box",
    }
    return value if value in valid else "auto"

def set_adjust_resampling(value: str):
    config = load_config()
    config["adjust_resampling"] = str(value).lower()
    save_config(config)

def set_adjustment_settings(enabled: bool, values=None):
    config = load_config()
    config["remember_adjustments"] = bool(enabled)
    if enabled:
        source = values or {}
        stored = {}
        for name, (minimum, maximum, default) in ADJUSTMENT_LIMITS.items():
            try:
                value = int(source.get(name, default))
            except (TypeError, ValueError):
                value = default
            stored[name] = max(minimum, min(maximum, value))
        for name in ADJUSTMENT_TOGGLE_NAMES:
            stored[name] = bool(source.get(name, False))
        config["adjustment_values"] = stored
    else:
        config.pop("adjustment_values", None)
    save_config(config)

import ctypes
from ctypes import wintypes

class SHFILEOPSTRUCTW(ctypes.Structure):
    _fields_ = [
        ("hwnd", wintypes.HWND),
        ("wFunc", wintypes.UINT),
        ("pFrom", ctypes.c_void_p),
        ("pTo", ctypes.c_void_p),
        ("fFlags", wintypes.WORD),
        ("fAnyOperationsAborted", wintypes.BOOL),
        ("hNameMappings", wintypes.LPVOID),
        ("lpszProgressTitle", wintypes.LPCWSTR)
    ]

FO_MOVE = 0x0001
FO_COPY = 0x0002
FO_DELETE = 0x0003
FOF_ALLOWUNDO = 0x0040
FOF_NOCONFIRMATION = 0x0010
FOF_SILENT = 0x0004
FOF_NOERRORUI = 0x0400
FOF_MULTIDESTFILES = 0x0001

def _windows_file_op_many(wFunc, sources, dest_folder: str, timeout_seconds: float = 3.0):
    source_paths = [
        os.path.abspath(source)
        for source in sources
        if source and os.path.exists(source)
    ]
    if not source_paths:
        return False

    if not os.path.exists(dest_folder):
        os.makedirs(dest_folder)

    deadline = time.monotonic() + max(0.0, timeout_seconds)
    delay = 0.05
    while True:
        # SHFileOperation accepts every source in one double-null-terminated list.
        # Keeping the selection in one operation lets Windows offer batch-wide
        # Replace/Skip choices when several destination names already exist.
        src_buf = ctypes.create_unicode_buffer("\0".join(source_paths) + '\0\0')
        dst_buf = ctypes.create_unicode_buffer(os.path.abspath(dest_folder) + '\0\0')

        op = SHFILEOPSTRUCTW()
        op.hwnd = 0
        op.wFunc = wFunc
        op.pFrom = ctypes.addressof(src_buf)
        op.pTo = ctypes.addressof(dst_buf)
        op.fFlags = FOF_NOERRORUI

        result = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
        if result == 0 and not op.fAnyOperationsAborted:
            add_recent_folder(dest_folder)
            return True
        if op.fAnyOperationsAborted:
            return None
        if result not in (32, 33):
            return False
        if time.monotonic() >= deadline:
            return False
        time.sleep(delay)
        delay = min(0.25, delay * 1.5)


def _windows_file_op(wFunc, source: str, dest_folder: str, timeout_seconds: float = 3.0):
    return _windows_file_op_many(wFunc, [source], dest_folder, timeout_seconds)


def _windows_file_op_pairs(wFunc, pairs, overwrite=False, owner_hwnd=0,
                           timeout_seconds: float = 3.0):
    exact_pairs = [
        (os.path.abspath(source), os.path.abspath(destination))
        for source, destination in pairs
        if source and destination and os.path.exists(source)
    ]
    if not exact_pairs:
        return False

    deadline = time.monotonic() + max(0.0, timeout_seconds)
    delay = 0.05
    while True:
        source_buffer = ctypes.create_unicode_buffer(
            "\0".join(source for source, _ in exact_pairs) + "\0\0"
        )
        destination_buffer = ctypes.create_unicode_buffer(
            "\0".join(destination for _, destination in exact_pairs) + "\0\0"
        )

        operation = SHFILEOPSTRUCTW()
        operation.hwnd = owner_hwnd or 0
        operation.wFunc = wFunc
        operation.pFrom = ctypes.addressof(source_buffer)
        operation.pTo = ctypes.addressof(destination_buffer)
        operation.fFlags = FOF_NOERRORUI | FOF_MULTIDESTFILES
        if overwrite:
            operation.fFlags |= FOF_NOCONFIRMATION

        result = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(operation))
        if result == 0 and not operation.fAnyOperationsAborted:
            for destination_folder in {
                os.path.dirname(destination) for _, destination in exact_pairs
            }:
                add_recent_folder(destination_folder)
            return True
        if operation.fAnyOperationsAborted:
            return None
        if result not in (32, 33):
            return False
        if time.monotonic() >= deadline:
            return False
        time.sleep(delay)
        delay = min(0.25, delay * 1.5)

def copy_file(source: str, dest_folder: str):
    try:
        return _windows_file_op(FO_COPY, source, dest_folder)
    except Exception as e:
        print(f"Error copying {source} to {dest_folder}: {e}")
        return False

def move_file(source: str, dest_folder: str):
    try:
        return _windows_file_op(FO_MOVE, source, dest_folder)
    except Exception as e:
        print(f"Error moving {source} to {dest_folder}: {e}")
        return False


def copy_files(sources: List[str], dest_folder: str):
    try:
        return _windows_file_op_many(FO_COPY, sources, dest_folder)
    except Exception as e:
        print(f"Error copying files to {dest_folder}: {e}")
        return False


def move_files(sources: List[str], dest_folder: str):
    try:
        return _windows_file_op_many(FO_MOVE, sources, dest_folder)
    except Exception as e:
        print(f"Error moving files to {dest_folder}: {e}")
        return False


def copy_file_pairs(pairs, overwrite=False, owner_hwnd=0):
    try:
        return _windows_file_op_pairs(
            FO_COPY, pairs, overwrite=overwrite, owner_hwnd=owner_hwnd
        )
    except Exception as error:
        print(f"Error copying files to exact destinations: {error}")
        return False


def move_file_pairs(pairs, overwrite=False, owner_hwnd=0):
    try:
        return _windows_file_op_pairs(
            FO_MOVE, pairs, overwrite=overwrite, owner_hwnd=owner_hwnd
        )
    except Exception as error:
        print(f"Error moving files to exact destinations: {error}")
        return False

def delete_files(paths: List[str], permanent: bool = False, timeout_seconds: float = 3.0) -> bool:
    if not paths:
        return False
    try:
        existing_paths = [os.path.abspath(path) for path in paths if os.path.exists(path)]
        if not existing_paths:
            return False

        deadline = time.monotonic() + max(0.0, timeout_seconds)
        delay = 0.05
        while True:
            src_buf = ctypes.create_unicode_buffer("\0".join(existing_paths) + "\0\0")
            op = SHFILEOPSTRUCTW()
            op.hwnd = 0
            op.wFunc = FO_DELETE
            op.pFrom = ctypes.addressof(src_buf)
            op.pTo = 0
            op.fFlags = FOF_NOCONFIRMATION | FOF_SILENT
            if not permanent:
                op.fFlags |= FOF_ALLOWUNDO

            result = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
            if result == 0 and not op.fAnyOperationsAborted:
                return True
            if op.fAnyOperationsAborted or result not in (32, 33):
                return False
            if time.monotonic() >= deadline:
                return False
            time.sleep(delay)
            delay = min(0.25, delay * 1.5)
    except Exception as e:
        print(f"Error deleting files: {e}")
        return False
