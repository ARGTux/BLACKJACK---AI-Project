# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['blackjack-chat.py'],
    pathex=[],
    binaries=[],
    datas=[('Suit Cards with Numbering', 'Suit Cards with Numbering'), ('Kings, Queens, Jacks, Aces', 'Kings, Queens, Jacks, Aces'), ('Card Back.png', '.'), ('casino-164235.mp3', '.'), ('settings.json', '.')],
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
    name='blackjack-chat',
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
