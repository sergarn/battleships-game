# -*- mode: python ; coding: utf-8 -*-
#
# PyInstaller spec for Морський Бій (Battleship).
#
# Build locally with:
#     pyinstaller MorskyiBiy.spec
#
# The GitHub Actions release workflow (.github/workflows/release.yml)
# uses this same spec file so local and CI builds stay identical.

from PyInstaller.utils.hooks import collect_all

# pygame (sound.py) ships its own SDL2 binaries and data files that
# PyInstaller's default analysis can miss — collect_all() pulls in
# everything (binaries, data files, and hidden imports) so the built
# .exe can actually play audio.
pygame_datas, pygame_binaries, pygame_hiddenimports = collect_all('pygame')

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=pygame_binaries,
    datas=pygame_datas,
    hiddenimports=pygame_hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='MorskyiBiy',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,      # no console window — this is a GUI app
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)
