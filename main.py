"""영상 만들기 실행: PC에서 서버를 켜고 앱 창을 연다. 같은 와이파이의 폰은 QR로 접속."""
import os, sys, time, shutil, threading, subprocess, webbrowser, multiprocessing

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
core = server = None   # 분석·렌더 작업 프로세스(spawn)가 이 파일을 다시 읽을 때 서버를 또 띄우지 않도록 main()에서 불러옴


def find_browser():
    cands = []
    if sys.platform == "win32":
        for base in (os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"), os.environ.get("PROGRAMFILES", r"C:\Program Files"),
                     os.environ.get("LOCALAPPDATA", "")):
            cands += [os.path.join(base, r"Microsoft\Edge\Application\msedge.exe"), os.path.join(base, r"Google\Chrome\Application\chrome.exe")]
    cands += [shutil.which(n) for n in ("msedge", "google-chrome", "chromium", "chrome")]
    return next((c for c in cands if c and os.path.exists(c)), None)


def keep_awake(on=True):
    """영상 만드는 동안·폰이 접속해 있는 동안 PC가 잠들지 않게 (윈도우)."""
    if sys.platform == "win32":
        try:
            import ctypes
            ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
            ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if on else 0))
        except Exception:
            pass


def main():
    global core, server
    import core, server
    if sys.stdout is None or "pythonw" in os.path.basename(sys.executable).lower():
        try:
            os.makedirs(core.DATA_DIR, exist_ok=True)
            log = open(os.path.join(core.DATA_DIR, "log.txt"), "a", encoding="utf-8", buffering=1)
            sys.stdout = sys.stderr = log
        except Exception:
            pass
    print("\n==== 시작", time.strftime("%Y-%m-%d %H:%M:%S"))
    rec = [r for r in server.S.g.get("recent", []) if os.path.isdir(r)]
    if rec:
        try:
            server.S.open(rec[0])
        except Exception as e:
            print("지난 프로젝트 열기 실패:", e)
    httpd = server.serve(int(server.S.g.get("port", 8765)))
    server.S.g["port"] = server.S.port
    server.S.save_global()
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.S.port}/#t={server.S.token}"
    print("PC:", url)
    print("폰:", f"http://{server.lan_ip()}:{server.S.port}/#t={server.S.token}")
    try:                                   # 업데이트로 필요한 부품이 바뀌었으면 한 번 설치
        import updater
        if updater.pending_pip():
            ok, out = updater.run_pip()
            print("업데이트 부품 설치:", "완료" if ok else "실패\n" + out)
    except Exception as e:
        print("업데이트 부품 설치 확인 실패:", e)
    br = find_browser()
    proc, launched = None, time.time()
    if "--reuse-window" in sys.argv:       # 업데이트 뒤 다시 켤 때: 열려 있던 창이 그대로 다시 붙음
        server.S.last_ping = time.time()
    elif br and "--browser" not in sys.argv:
        prof = os.path.join(core.DATA_DIR, ".app_window")
        proc = subprocess.Popen([br, f"--app={url}", f"--user-data-dir={prof}", "--window-size=1440,920",
                                 "--no-first-run", "--no-default-browser-check", "--disable-features=Translate"])
    else:
        webbrowser.open(url)
    keep_awake(True)
    # PC 창을 닫고, 폰도 1분 넘게 안 쓰고, 하는 작업도 없으면 종료
    while True:
        time.sleep(3)
        busy = server.busy("main") or server.busy("aux")
        window_open = proc is not None and proc.poll() is None
        if proc is not None and proc.poll() is not None and time.time() - launched < 10:
            proc = None  # 이미 떠 있던 브라우저에 넘겨준 경우
            window_open = False
        idle = time.time() - server.S.last_ping > 60
        if server.S.restart and not busy:
            break
        if not busy and not window_open and idle:
            break
    keep_awake(False)
    httpd.shutdown()
    httpd.server_close()
    server.S.reset_pool()
    if server.S.restart:                   # 새 버전으로 다시 켜기 (창은 그대로)
        print("업데이트 적용: 다시 켜요")
        subprocess.Popen([sys.executable, os.path.abspath(__file__), "--reuse-window"], cwd=os.path.dirname(os.path.abspath(__file__)))


if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
