# SPDX-License-Identifier: GPL-3.0-only
"""Produce a version-pinned build tree without modifying the validated checkout."""
import hashlib
import pathlib
import struct
import subprocess
from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QImage

root = pathlib.Path(__file__).resolve().parents[1]
repo = root / "RobloxAccountManager"
target = root / ".cache" / "hb-source-26"
tag = "90591aa643b1415ff5ffeff4df2f7b9e2a0f2715"


def git(*args):
    return subprocess.check_output(["git","-C",str(repo),*args])


def prepare():
    if git("rev-parse","HEAD").decode().strip()!=tag or git("status","--porcelain","--","src"):
        raise RuntimeError("Unexpected upstream source revision")
    target.mkdir(exist_ok=True,parents=True)
    for path in git("ls-files","src").decode().splitlines():
        original = (repo/path).read_bytes().replace(b"\r\n",b"\n")
        data = original
        if path=="src/classes/account_manager.py":
            if hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()!="c418b65f83223dcb36d3060c3bcc2323619bc062":
                raise RuntimeError("Unexpected account module")
            # Remove password form observer, persisted field detection and capture.
            skip = {637,640,993,*range(645,658),*range(712,715),*range(807,818)}
            data = b"".join(line for i,line in enumerate(data.splitlines(True),1) if i not in skip)
            data = data.replace(b"'password':   saved_password or ''",b"'password':   ''")
            if any(key in data for key in (b"capturePassword",b"_ram_pw",b"saved_password")):
                raise RuntimeError("Password collection still present")
            marker=b"    def launch_roblox("
            if marker not in data or data.split(marker)[1]!=original.split(marker)[1]:
                raise RuntimeError("Launch path modified")
            data=data.replace(b'custom_launcher_path=""):\n        # All entry points',
                b'custom_launcher_path="", *, _hb_check=None):\n        # All entry points')
            data=data.replace(b'            return self._launch_roblox(',
                b'            if _hb_check and not _hb_check(): return False\n            return self._launch_roblox(')
            assert b"_hb_check=None" in data and b"not _hb_check()" in data
            marker=b"                    instance_script = javascript_list"
            assert data.count(marker)==1
            data=data.replace(marker,b"                    from signin_browser import check_login_page\n                    check_login_page(driver)\n"+marker)
            data=data.replace(b'"The browser opened but the Roblox login page could not be loaded.",',
                b'"Roblox: priority shed. Reessayez plus tard / Please try again later." if str(e)=="ROBLOX_PRIORITY_SHED" else "Roblox login page unavailable.",')
            start=data.index(b"    def add_account(")
            end=data.index(b"                if not setup_result:",start)
            begin=data.index(b"                setup_result = self.setup_browser_driver(",start,end)
            data=data[:begin]+b"""                if browser is None and not browser_path:
                    from signin_browser import setup
                    setup_result = setup(self)
                else:
                    setup_result = self.setup_browser_driver(browser=browser, browser_path=browser_path, interactive=True)
"""+data[end:]
            data=data.replace(b"            return self._launch_roblox(",b"            from stats_preference import disable_stats\n            disable_stats()\n            return self._launch_roblox(")
        if path=="src/classes/roblox_api.py":
            # Never include a private link, token fragment or resolver exception.
            for fragment in (b"Resolving share link code:",b"Private server (link code:",b"resolve-link request failed:",b"Failed to resolve share URL:"):
                data=b"".join(line[:len(line)-len(line.lstrip())]+b"pass\n" if fragment in line else line for line in data.splitlines(True))
        if path=="src/features/windows_startup.py":
            data=data.replace(b'main_path = os.path.join(get_app_dir(), "src", "main.py")',b'main_path = os.path.abspath(sys.argv[0])')
            start=data.index(b"    icon_candidates = [")
            end=data.index(b"    return OperationResult.success",start)
            data=data[:start]+b'    icon_path = target if getattr(sys,"frozen",False) else os.path.join(working_directory, "HELBLOX.ico")\n\n'+data[end:]
        if path=="src/features/avatars.py":
            data=data.replace(b'"size": "100x100"',b'"size": "180x180"')
        if path=="src/features/auto_rejoin.py":
            data=data.replace(b"                self.account, place_id, private_server,\n                launcher_preference=",b"                self.account, place_id, private_server, _hb_stop=self._stop,\n                launcher_preference=")
            assert b"_hb_stop=self._stop" in data
            marker=b"                if candidates:\n"
            assert data.count(marker)==1
            data=data.replace(marker,b"""                if tracker and hasattr(self, "evidence"):
                    candidates.update(key for key,(tag,stage) in self.evidence.snapshot.items()
                                      if tag==tracker and stage in ("loading","active"))
                if candidates:
""")
            # A late client must not be killed on a tracking timeout.
            begin=data.index(b"            for identity in matching_identities:")
            end=data.index(b"            return False\n        finally:",begin)
            data=data[:begin]+b"            if matching_identities:\n                self._emit('ERROR: late client detected')\n"+data[end:]
            marker=b"            if not ok:\n                return False\n\n            launched_at"
            assert marker in data
            data=data.replace(marker,b"""            if not ok:
                if getattr(ok,"code","") in {"COOKIE_INVALID","CAPTCHA_REQUIRED","CHALLENGE_REQUIRED","FORBIDDEN","ACCOUNT_BANNED","ACCESS_DENIED","PRIVATE_SERVER_INVALID"} :
                    self._stop.set()
                    self._emit("ERROR: access restricted")
                return False

            launched_at""")
            # Never adopt or terminate an independently opened client.
            data=data.replace(b"return set(found) | _launched_processes_for_user",b"return _launched_processes_for_user")
            data=data.replace(b"    found = scan_pid_uid_map(wanted).get(normalized_user_id, set())",b"")
            data=data.replace(b"resolved_user_id = presence_mod._get_user_id_from_pid(identity[0], set())",b"return False")
            data=data.replace(b'        return str(resolved_user_id or "") == str(user_id)',b'')
        if path=="src/features/settings_store.py":
            data=data.replace(b"    write_json_atomic(",b"    from vault import checkpoint\n    checkpoint(_SETTINGS_PATH)\n    write_json_atomic(")
        if path=="src/utils/ui.py":
            data=data.replace(b"remove_btn.setFixedWidth(86)",b"remove_btn.setMinimumWidth(96)")
            data=data.replace(b'            os.path.join(get_data_dir(), "icon.ico"),\n            icon_path,',b'            icon_path,')
            assert b'self.install_stop_button' not in data
            data = data.replace(b'act_copy_cookie.setEnabled(copy_cookie_enabled)',
                b'for private_action in (act_copy_cookie,act_copy_pass,act_copy_up): private_action.setVisible(False)')
        if path=="src/utils/ui.py":
            data=data.replace(b"Evanovar's Roblox Account Manager",b"HELBLOX").replace(b"Evanovar RAM",b"HELBLOX")
        if path=="src/features/account_actions.py":
            start=data.index(b"    browser_result = get_browser_result()",data.index(b"def add_account_browser("))
            end=data.index(b"    def _worker()",start)
            data=data[:start]+b"    browser = None\n"+data[end:]
            data=data.replace(b'settings.get("launch_delay_seconds", 0.5)',b'settings.get("launch_delay_seconds", 1.0)')
            start=data.index(b"def get_launch_delay_seconds(")
            end=data.index(b"def _wait_between_launches(",start)
            data=data[:start]+data[start:end].replace(b"return 0.5",b"return 1.0")+data[end:]
        # Delay optional presentation and network modules until their first use.
        # Pinned Python 3.15, generated build tree only. No account/launcher changes.
        deferred={
            "src/utils/theme_background.py": b"from PySide6.QtMultimedia import QMediaPlayer, QVideoSink",
            "src/utils/ui.py": b"from utils.theme_editor import ThemeEditor",
            "src/features/websocket_server.py": b"import websockets",
        }
        if path in deferred:
            line=deferred[path]
            if data.splitlines().count(line)!=1:
                raise RuntimeError("Unexpected optional module import")
            data=data.replace(line,b"lazy "+line,1)
        if path=="src/features/websocket_server.py":
            # The server is disabled in HELBLOX; avoid loading its event loop.
            if data.splitlines().count(b"import asyncio")!=1:
                raise RuntimeError("Unexpected event loop import")
            data=data.replace(b"import asyncio",b"lazy import asyncio",1)
        if original!=data:
            data=b"# HELBLOX: privacy changes, 2026-12-27; original Evanovar GPL-3.0\n"+data
        dest=target/path
        dest.parent.mkdir(exist_ok=True,parents=True)
        if not dest.exists() or dest.read_bytes()!=data:
            dest.write_bytes(data)
    # Lossless square viewport on the supplied JPEG, no aspect distortion.
    img=QImage(str(next(root.glob("5077193A*.jpg"))))
    if img.width()!=1344 or img.height()!=756:
        raise RuntimeError("Missing official HELBLOX artwork")
    from artwork import sun,build_masks
    icon=sun(img)
    build_masks(target/"masks")
    sizes=[16,24,32,48,64,128,256]
    header=struct.pack("<HHH",0,1,len(sizes))
    pixels=b""
    for edge in sizes:
        buffer=QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        scaled=icon.scaledToWidth(edge, Qt.TransformationMode.SmoothTransformation)
        if not scaled.save(buffer,"PNG"):
            raise RuntimeError("Icon encoder")
        chunk=bytes(buffer.data())
        header+=struct.pack("<BBBBHHII",edge%256,edge%256,0,0,1,32,len(chunk),6+16*len(sizes)+len(pixels))
        pixels+=chunk
    (target/"HELBLOX.ico").write_bytes(header+pixels)


if __name__=="__main__":
    prepare()

