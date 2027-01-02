# SPDX-License-Identifier: GPL-3.0-only
"""HELBLOX desktop. Delegate engine pages to the unmodified Evanovar checkout."""
import os
import sys
import tempfile
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)
ROOT = Path(sys._MEIPASS) if FROZEN else Path(__file__).resolve().parents[1]
HOME_DIR = Path(sys.executable).parent if FROZEN else ROOT
if sys.argv[1:2]==["--apply-release"]:
    from updates import apply_release
    apply_release()
    raise SystemExit()
if not FROZEN:
    from prepare import prepare, target
    if "--window-log-probe" not in sys.argv:
        prepare()
    sys.path.insert(0, str(target / "src"))
if sys.argv[1:2] == ["--window-log-probe"]:
    from features.window_log_probe import helper_main
    raise SystemExit(helper_main(sys.argv[2:]))

import ctypes
from PySide6.QtCore import QLockFile, QTimer, Qt
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication, QMessageBox


def run():
    testing = "--smoke" in sys.argv
    from identity import APP_ID
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    # Physical pixels throughout Win32 placement, including mixed-DPI displays.
    ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    app = QApplication(sys.argv)
    ctypes.windll.user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
    app.setApplicationName("HELBLOX")
    if testing:
        data=Path(tempfile.mkdtemp(prefix="helblox-smoke-"))
    else:
        from profile_store import initialize
        try:
            data=initialize(HOME_DIR)
            if data is None:
                return 2
        except (OSError,ValueError,RuntimeError):
            QMessageBox.warning(None,"HELBLOX","Migration impossible : profil occupé, inaccessible ou non chiffré. / Profile busy, unavailable or not encrypted.")
            return 3
    lock = QLockFile(str(data / "helblox.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        from startup import activate,record
        if not testing and activate(lock):
            record("window-restored")
            return 0
        if not lock.tryLock(250):
            record("profile-busy")
            QMessageBox.warning(None,"HELBLOX","Le profil est utilisé par une autre version ou une fenêtre qui ne répond pas. Quittez HELBLOX depuis la zone de notification, puis réessayez. Ne supprimez pas le profil.\n\nProfile in use. Exit the previous HELBLOX instance from the tray, then retry.")
            return 2
    if not testing and ctypes.windll.user32.FindWindowW(None, "Evanovar's Roblox Account Manager"):
        QMessageBox.information(None, "HELBLOX", "Fermez le gestionnaire déjà actif avant d’ouvrir ce profil.")
        return 2
    os.environ.update(RAM_DATA_DIR=str(data), SE_AVOID_STATS="true", SE_AVOID_BROWSER_DOWNLOAD="true",
                      SE_CACHE_PATH=str(data / "selenium"), TEMP=str(data), TMP=str(data))
    from vault import migrate
    try:
        if migrate(data):
            QMessageBox.information(None,"HELBLOX","Préférences restaurées / Preferences restored")
    except (OSError,ValueError):
        QMessageBox.critical(None,"HELBLOX","Profil illisible, arrêt sans écrasement. / Unreadable profile, stopped without overwriting.")
        return 3
    from utils import app_paths
    app_paths.initialize_data_dir()
    if Path(app_paths.get_data_dir()).resolve() != data.resolve():
        raise RuntimeError("Profil inattendu")
    from classes.encryption import EncryptionConfig
    cfg = EncryptionConfig(str(data / "encryption_config.json"))
    if not cfg.is_encryption_enabled():
        if (data / "saved_accounts.json").exists():
            QMessageBox.warning(None, "HELBLOX", "Ce profil doit être chiffré avant utilisation.")
            return 3
        cfg.enable_hardware_encryption()
    from features import settings_store as prefs, roblox_settings
    if prefs.get("multi_roblox_method","default") != "default":
        QMessageBox.warning(None, "HELBLOX", "Seule la configuration Default a été validée.")
        return 3
    if roblox_settings.has_startup_customizations() or any(prefs.get(k, False) for k in ("roblox_installer_fix", "optimize_roblox_ram", "websocket_enabled")):
        QMessageBox.warning(None, "HELBLOX", "Désactivez les réglages automatiques du client, Installer Fix, RAM Boost et WebSocket.")
        return 3
    QFontDatabase.addApplicationFont(str(ROOT / "Oxanium.ttf"))
    from language import Language
    app.hb_language = Language(bool(prefs.get("hb_english",False)))
    from shell import Dawn
    from studio import Studio as Helblox
    from utils import ui
    from PySide6.QtGui import QIcon
    app.setWindowIcon(QIcon(str((ROOT if FROZEN else target)/"HELBLOX.ico")))
    if testing:
        def fail(*args):
            raise RuntimeError("Smoke startup failed")
        ui._show_error=fail
    dawn = Dawn(ROOT)
    if not prefs.get("hb_fast",False):
        dawn.show()
    dawn.status("Configuration", .15)
    # Only the presentation factory changes; ui.main owns the encrypted profile lifecycle.
    ui.AccountManagerUIQt = Helblox
    ui.splash = dawn
    Helblox.testing = testing
    Helblox.data_dir = data
    Helblox.root = ROOT
    icon = (ROOT if FROZEN else target) / "HELBLOX.ico"
    Helblox.official_icon=icon
    try:
        result = ui.main(str(icon))
    finally:
        lock.unlock()
    if testing and not Helblox.passed:
        return 4
    return result


if __name__ == "__main__":
    from startup import record
    try:
        result=run()
        if result:record("exit",int(result))
        raise SystemExit(result)
    except Exception as error:
        record("startup-error",type(error).__name__)
        ctypes.windll.user32.MessageBoxW(None,"Impossible de démarrer HELBLOX. Diagnostic local : %LOCALAPPDATA%\\HELBLOX\\startup.log\nHELBLOX could not start. See the local startup log.","HELBLOX",16)
        raise SystemExit(3)

