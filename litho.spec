# -*- mode: python ; coding: utf-8 -*-
#
# Build with: uv run pyinstaller litho.spec
# Output lands in dist/litho — a standalone onefile executable, no venv
# needed at runtime. No --icon: PyInstaller only embeds an icon into the
# EXE on Windows/macOS, it's a no-op on Linux — the desktop entry's Icon=
# key and the runtime QIcon set in main_window.py cover it here instead.

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[],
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
    a.binaries,
    a.datas,
    [],
    name='litho',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
