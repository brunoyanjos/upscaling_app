# -*- mode: python ; coding: utf-8 -*-

import os
from pathlib import Path

from PyInstaller.utils.hooks import collect_all


PROJECT_ROOT = Path(SPECPATH).resolve().parents[1]
SOURCE_DIR = PROJECT_ROOT / "src"
ENTRY_POINT = SOURCE_DIR / "upscaling_app" / "gui" / "ssdi_window.py"
APP_DATABASE = PROJECT_ROOT / "data" / "app" / "upscaling_app.sqlite"
APP_ICON_PNG = PROJECT_ROOT / "assets" / "app_icon.png"
APP_ICON_ICO = PROJECT_ROOT / "assets" / "app_icon.ico"
VERSION_INFO = PROJECT_ROOT / "packaging" / "windows" / "version_info.txt"

for required_file in (APP_DATABASE, APP_ICON_PNG, APP_ICON_ICO, VERSION_INFO):
    if not required_file.is_file():
        raise FileNotFoundError(f"Required packaging file not found: {required_file}")

jax_datas, jax_binaries, jax_hiddenimports = collect_all("jax")
jaxlib_datas, jaxlib_binaries, jaxlib_hiddenimports = collect_all("jaxlib")

a = Analysis(
    [str(ENTRY_POINT)],
    pathex=[str(SOURCE_DIR)],
    binaries=jax_binaries + jaxlib_binaries,
    datas=[
        (str(APP_DATABASE), "data/app"),
        (str(APP_ICON_PNG), "assets"),
    ] + jax_datas + jaxlib_datas,
    hiddenimports=jax_hiddenimports + jaxlib_hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="UpscalingApp",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=os.environ.get("UPSCALING_BUILD_CONSOLE") == "1",
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(APP_ICON_ICO),
    version=str(VERSION_INFO),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="UpscalingApp",
)
