# SPDX-License-Identifier: GPL-3.0-only
"""Select a WebDriver engine, never an existing browser profile."""
import ctypes
from pathlib import Path
from features import browsers

def https_handler():
    size=ctypes.c_ulong(32768)
    buf=ctypes.create_unicode_buffer(size.value)
    # ASSOCF_IS_PROTOCOL / ASSOCSTR_EXECUTABLE
    if ctypes.windll.shlwapi.AssocQueryStringW(0x1000,2,"https","open",buf,ctypes.byref(size))==0:
        return Path(buf.value)

def descriptor(path):
    if not path or not path.is_file():return None
    folder=path.parent
    if (folder/"xul.dll").is_file() and (folder/"application.ini").is_file():key="firefox"
    elif path.name.lower()=="msedge.exe":key="edge"
    elif ((folder/"chrome.dll").is_file() or any(folder.glob("*/chrome.dll"))
          or (folder/"chrome_elf.dll").is_file()):key="chrome"
    else:return None
    return browsers.BrowserDescriptor(key,path.stem,key,str(path)).as_dict()

def setup(manager):
    browser=descriptor(https_handler())
    if browser:
        result=manager.setup_browser_driver(browser=browser,interactive=True)
        if result:return result
    return browsers.OperationResult.failure("NO_DRIVER_BROWSER","HELBLOX",
        "Navigateur par défaut incompatible ou pilote indisponible. Vérifiez le navigateur et son pilote WebDriver (Chromium, Edge ou Firefox). / Default browser or driver unavailable. Check your browser and WebDriver (Chromium, Edge or Firefox).")

def check_login_page(driver):
    # Check only the error document, never form fields or session data.
    import time
    check="return document.body?.innerText.trim().toLowerCase() === 'priority shed' ? (performance.getEntriesByType('navigation')[0]?.responseStatus || -1) : 0"
    status=driver.execute_script(check)
    if not status:return
    if status in (200,500,502,503,504):
        time.sleep(5)
        if driver.execute_script(check)==status:
            driver.refresh()
            time.sleep(1)
    if driver.execute_script(check):
        raise RuntimeError("ROBLOX_PRIORITY_SHED")
