# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for building macOS RouteMapEditor.app bundle."""

from pathlib import Path

icon_icns = Path('assets/app_icon.icns')
icon_arg = str(icon_icns) if icon_icns.exists() else None

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[('assets/app_icon.png', 'assets')],
    hiddenimports=[],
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
    name='RouteMapEditor',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name='RouteMapEditor',
)

app = BUNDLE(
    coll,
    name='RouteMapEditor.app',
    icon=icon_arg,
    bundle_identifier='com.routemapeditor.app',
    info_plist={
        'CFBundleName': 'RouteMapEditor',
        'CFBundleDisplayName': 'RouteMapEditor',
        'CFBundleShortVersionString': '1.0.0',
        'NSHighResolutionCapable': True,
    },
)
