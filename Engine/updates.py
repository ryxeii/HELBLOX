# SPDX-License-Identifier: GPL-3.0-only
"""Release trust is pinned in the executable, never supplied by a release."""
from pathlib import Path
import base64,hashlib,json,os,re,shutil,subprocess,sys,tempfile,time
from urllib.parse import urlsplit

VERSION="2.6"
REPOSITORY="ryxeii/HELBLOX"  # owner/repository
PUBLIC_KEY="yTqdhmgdETiAcFg/g1kotMwnccZiQhYFbhdVrLlU/iA="  # base64 of the raw 32-byte Ed25519 public key
LIMIT=300*1024*1024
BINARY="HELBLOX.exe"

def version(value):
    if not re.fullmatch(r"v?(?:0|[1-9]\d{0,5})\.(?:0|[1-9]\d{0,5})(?:\.\d{1,6})?",value,re.ASCII):
        raise ValueError("version")
    a,b,*patch=map(int,value.removeprefix("v").split("."))
    return a,b,patch[0] if patch else 0

def key():
    from Crypto.Signature import eddsa
    return eddsa.import_public_key(base64.b64decode(PUBLIC_KEY,validate=True))

def configured():
    if not re.fullmatch(r"[\w.-]+/[\w.-]+",REPOSITORY,re.ASCII) or not PUBLIC_KEY:return False
    try:return key().curve=="Ed25519"
    except (ValueError,TypeError):return False

def verify(raw,signature):
    from Crypto.Signature import eddsa
    if not configured():raise ValueError("disabled")
    eddsa.new(key(),"rfc8032").verify(raw,signature)
    meta=json.loads(raw)
    if not re.fullmatch(r"[0-9]+\.[0-9]+",meta["version"]) or version(meta["version"])<=version(VERSION):raise ValueError("version")
    if meta["product"]!="HELBLOX Windows x64" or not re.fullmatch("[0-9a-f]{64}",meta["sha256"]):raise ValueError("product")
    return meta

def request(url,limit,progress=None):
    import requests
    with requests.get(url,timeout=(6,20),stream=True,headers={"User-Agent":"HELBLOX/"+VERSION}) as r:
        r.raise_for_status()
        if urlsplit(r.url).scheme!="https":raise ValueError("transport")
        total=int(r.headers.get("content-length",0))
        data=bytearray()
        for block in r.iter_content(131072):
            data.extend(block)
            if len(data)>limit:raise ValueError("size")
            if progress:progress(min(99,100*len(data)//total) if total else -1)
        return bytes(data)

def latest():
    if not configured():raise ValueError("disabled")
    release=json.loads(request("https://api.github.com/repos/"+REPOSITORY+"/releases/latest",1024*1024))
    tag=release["tag_name"]
    if version(tag)<=version(VERSION):return None
    if release.get("draft") or release.get("prerelease"):return None
    prefix="https://github.com/"+REPOSITORY+"/releases/download/"+tag+"/"
    raw=request(prefix+"release.json",65536)
    sig=request(prefix+"release.sig",64)
    meta=verify(raw,sig)
    if version(tag)!=version(meta["version"]):raise ValueError("tag")
    return meta,raw,sig,prefix

def digest(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def download(info,progress):
    meta,raw,sig,prefix=info
    data=request(prefix+BINARY,LIMIT,progress)
    if hashlib.sha256(data).hexdigest()!=verify(raw,sig)["sha256"]:raise ValueError("digest")
    stage=Path(tempfile.mkdtemp(prefix="hb-release-"))
    (stage/"release.json").write_bytes(raw)
    (stage/"release.sig").write_bytes(sig)
    (stage/"candidate.bin").write_bytes(data)
    return stage

def install(stage,target,smoke):
    meta=verify((stage/"release.json").read_bytes(),(stage/"release.sig").read_bytes())
    if target.name!=BINARY or target.is_symlink() or not target.is_file():raise ValueError("target")
    backup=Path(tempfile.mkdtemp(dir=target.parent,prefix="rollback-"+VERSION+"-"))
    candidate=backup/"candidate.bin"
    shutil.copyfile(stage/"candidate.bin",candidate)
    if digest(candidate)!=meta["sha256"]:raise ValueError("digest")
    old=backup/BINARY
    shutil.copy2(target,old)
    if digest(old)!=digest(target):raise ValueError("backup")
    os.replace(candidate,target)
    try:
        if digest(target)!=meta["sha256"] or not smoke(target):raise RuntimeError("smoke")
    except Exception:
        os.replace(old,target)
        raise
    return backup

def child_env():
    return dict(os.environ,PYINSTALLER_RESET_ENVIRONMENT="1")

def handoff(stage):
    if not configured() or not getattr(sys,"frozen",False):raise ValueError("disabled")
    target=Path(sys.executable)
    if target.name!=BINARY:raise ValueError("target")
    helper=stage/"apply.exe"
    shutil.copy2(target,helper)
    if digest(helper)!=digest(target):raise ValueError("helper")
    subprocess.Popen([helper,"--apply-release",str(target),str(os.getpid())],env=child_env(),cwd=stage)

def restart(target):
    import psutil,win32gui,win32process,ctypes
    from ctypes import wintypes
    from startup import MARK
    launch=subprocess.Popen([str(target)],cwd=target.parent,env=child_env())
    # Only the newly launched onefile tree can acknowledge this installation.
    deadline=time.monotonic()+90
    while launch.poll() is None and time.monotonic()<deadline:
        try:
            children=psutil.Process(launch.pid).children(recursive=True)
            pids={launch.pid}|{p.pid for p in children if Path(p.exe())==target}
            found=[]
            def check(h,_):
                if win32process.GetWindowThreadProcessId(h)[1] in pids and ctypes.windll.user32.GetPropW(wintypes.HWND(h),MARK):
                    found.append(h)
            win32gui.EnumWindows(check,None)
            if found:
                time.sleep(2)
                if launch.poll() is None and win32gui.IsWindow(found[0]):return True
        except (psutil.Error,OSError,win32gui.error):pass
        time.sleep(.25)
    return False

def apply_release():
    import ctypes,psutil
    try:
        if not configured() or not getattr(sys,"frozen",False):raise ValueError()
        target=Path(sys.argv[2]).resolve(strict=True)
        try:psutil.Process(int(sys.argv[3])).wait(60)
        except psutil.NoSuchProcess:pass
        # The onefile bootloader can outlive its GUI process.
        for _ in range(120):
            if not any(p.info.get("exe") and Path(p.info["exe"])==target for p in psutil.process_iter(["exe"])):break
            time.sleep(.25)
        else:raise TimeoutError()
        if digest(target)!=digest(Path(sys.executable)):raise ValueError("version changed")
        def smoke(path):
            return subprocess.run([path,"--smoke"],cwd=path.parent,env=child_env(),timeout=120).returncode==0
        backup=install(Path(sys.executable).parent,target,smoke)
        if restart(target):return
        # Never overwrite a running image or a changed binary.
        if digest(backup/BINARY)==digest(Path(sys.executable)):
            os.replace(backup/BINARY,target)
        raise RuntimeError("restart")
    except Exception:
        msg="Échec de mise à jour. Vérifiez la version et le dossier rollback. / Update failed. Check the version and rollback folder."
    ctypes.windll.user32.MessageBoxW(None,msg,"HELBLOX",0)
