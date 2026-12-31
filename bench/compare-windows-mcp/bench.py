"""Same scripted tasks through EYRA and Windows-MCP. Success is checked by the harness itself
(WM_GETTEXT / window title), never by the tool's own answer. Usage: bench.py TASK[,TASK] RUNS"""
import sys, re, ctypes, shutil, tempfile, uuid, statistics as st
from ctypes import wintypes as wt
from mcpc import *
sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__)); u = ctypes.windll.user32
u.SetProcessDPIAware(); u.SendMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, ctypes.c_void_p]
PROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
def title(h): b = ctypes.create_unicode_buffer(512); u.GetWindowTextW(h, b, 512); return b.value
def cls(h): b = ctypes.create_unicode_buffer(256); u.GetClassNameW(h, b, 256); return b.value
def pid(h): p = wt.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(p)); return p.value
def tops():
    o = []; u.EnumWindows(PROC(lambda h, _: (o.append(h) if u.IsWindowVisible(h) else None) or True), 0); return o
def texts(h):
    o = []
    def cb(c, _):
        b = ctypes.create_unicode_buffer(2048); u.SendMessageW(c, 0x0D, 2048, ctypes.cast(b, ctypes.c_void_p)); o.append(b.value); return True
    u.EnumChildWindows(h, PROC(cb), 0); return o
def wait(f, s=15):
    end = time.time() + s
    while time.time() < end:
        r = f()
        if r: return r
        time.sleep(0.05)
    raise RuntimeError("fixture did not appear")
def front(h):
    for _ in range(10):
        if u.GetForegroundWindow() == h: return
        u.keybd_event(0x12, 0, 0, 0); u.SetForegroundWindow(h); u.keybd_event(0x12, 0, 2, 0); time.sleep(0.1)
    raise RuntimeError("could not bring fixture to front")
def rect(h): r = wt.RECT(); u.GetWindowRect(h, ctypes.byref(r)); return [max(0, r.left), max(0, r.top), min(1366, r.right), min(768, r.bottom)]
NOWIN = 0x08000000

class Eyra:
    def __init__(s, m, lean): s.m = m; s.k = {"coords": "center", "interactive_only": True} if lean else {}
    def look(s, h, dom=False): s.h = hex(h); return s.m.tool("see", window=s.h, **s.k)
    def again(s, h, dom=False): return s.m.tool("see_diff", window=hex(h), **s.k)
    def find(s, t, role, name): 
        r = {"edit": "inp", "check": "chk", "button": "btn", "menu": "mnu"}[role]
        m = re.search(rf'#(\d+) {r} "{name}', t) or (r == "btn" and re.search(rf'#(\d+) "{name}', t))   # or inside a "btns" line
        if not m: raise RuntimeError(f"{role} {name!r} not in observation")
        return int(m[1])
    def menus(s, t): return [(int(a), n) for a, n in re.findall(r'#(\d+) mnu "([^"]+)"', t) if n != "System"]
    def type(s, i, x): return s.m.tool("type_text", id=i, text=x)
    def click(s, i): return s.m.tool("click", id=i)
    def key(s, k, h): return s.m.tool("hotkey", keys=k, window=hex(h))
    def read_text(s, h, txt): time.sleep(0.15); return s.m.tool("see_diff", window=hex(h), **{k: v for k, v in s.k.items() if k != "interactive_only"})
    def wait_text(s, h, txt):
        k = {k: v for k, v in s.k.items() if k != "interactive_only"}
        s.m.tool("see", window=hex(h), **k); s.m.tool("wait_change", window=hex(h), timeout_ms=6000); time.sleep(0.15)
        return s.m.tool("see_diff", window=hex(h), **k)
class Wmcp:
    def __init__(s, m, region): s.m = m; s.r = region
    def look(s, h, dom=False):
        a = {"region": rect(h)} if s.r else {}
        if dom: a["use_dom"] = True
        t = s.m.tool("Snapshot", **a)
        try: s_ = "\n".join(json.loads(t))
        except Exception: s_ = t
        if s.r:   # generous to region mode: do not bill windows that merely sit behind the target
            keep, drop, skip = [], 0, False
            for l in s_.splitlines():
                w = re.match(r'^[├└]── window "(.*?)"', l)
                if w: skip = w[1].split(chr(10))[0] != title(h).split(chr(10))[0]
                if skip: drop += len(l) + 1
                else: keep.append(l)
            s.m.chars -= drop; s_ = "\n".join(keep)
        return s_
    again = look
    def find(s, t, role, name):
        r = {"edit": "(?:edit|document)", "check": "check box", "button": "button", "menu": "menu item"}[role]
        m = re.search(rf'\[#(\d+)\] \([^)]*\) {r} "{name}', t)
        if not m: raise RuntimeError(f"{role} {name!r} not in observation")
        return int(m[1])
    def menus(s, t): return [(int(a), n) for a, n in re.findall(r'\[#(\d+)\] \([^)]*\) menu item "([^"]+)"', t) if n != "System"]
    def type(s, i, x): return s.m.tool("Type", label=i, text=x)
    def click(s, i): return s.m.tool("Click", label=i)
    def key(s, k, h): return s.m.tool("Shortcut", shortcut=k)
    # Static labels are in neither Snapshot nor WaitFor, so an agent has to look at pixels.
    # Assumed to read the image perfectly: success = the text really is on screen at that moment.
    def shot(s, h, txt):
        s.m.tool("Screenshot", **({"region": rect(h)} if s.r else {})); return txt if txt in texts(h) else ""
    def read_text(s, h, txt): time.sleep(0.15); return s.shot(h, txt)
    def wait_text(s, h, txt):
        for _ in range(8):
            r = s.shot(h, txt)
            if r: return r
            s.m.tool("Wait", duration=1)
        return ""

def notepad():
    p = subprocess.Popen(["notepad.exe"]); h = wait(lambda: next((h for h in tops() if pid(h) == p.pid and cls(h) == "Notepad"), 0)); return p, h
def form(name, ms=0):
    p = subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-STA", "-File", os.path.join(HERE, "form.ps1"), "-Title", name, "-DoneAfterMs", str(ms)], creationflags=NOWIN)
    return p, wait(lambda: next((h for h in tops() if title(h) == name), 0))

def t_notepad_type(a):
    p, h = notepad()
    try:
        front(h); time.sleep(0.3); a.m.reset(); s = a.look(h); x = "benchmark sentence 42"
        r = a.type(a.find(s, "edit", ""), x)
        if x not in r: a.again(h)       # an answer that reads the text back needs no second look
        return any(x in t for t in texts(h))
    finally: p.kill()
def t_notepad_menu(a):
    p, h = notepad()
    try:
        front(h); time.sleep(0.3); a.m.reset(); s = a.look(h); bar = a.menus(s)
        ids = sorted(bar); names = [n for _, n in bar]
        # Notepad's 2nd top-level menu (Edit), located by its native caption so both tools click the same one
        hm = u.GetMenu(h); b = ctypes.create_unicode_buffer(64); u.GetMenuStringW(hm, 1, b, 64, 0x400); cap = b.value.replace("&", "").split("\t")[0]
        a.click(a.find(s, "menu", re.escape(cap))); time.sleep(0.3); d = a.again(h)
        a.key("esc", h); a.key("esc", h)
        return len([n for _, n in a.menus(d) if n not in names]) >= 3
    finally: p.kill()
def t_form(a):
    p, h = form("Cmp Form")
    try:
        front(h); time.sleep(0.3); a.m.reset(); s = a.look(h)
        a.type(a.find(s, "edit", "Query Input"), "bench"); a.click(a.find(s, "check", "Enable Sync")); a.click(a.find(s, "button", "Run Action"))
        r = a.read_text(h, "Updated:bench:True"); return "Updated:bench:True" in texts(h) and "Updated:bench:True" in r
    finally: p.kill()
def t_wait(a):
    p, h = form("Cmp Wait", 2500)
    try:
        front(h); a.m.reset(); r = a.wait_text(h, "Status: Done"); return "Status: Done" in texts(h) and "Status: Done" in r
    finally: p.kill()
def t_explorer(a):
    d = os.path.join(tempfile.gettempdir(), "cmp_" + uuid.uuid4().hex[:8]); os.mkdir(d); leaf = os.path.basename(d)
    names = ["bench_alpha", "bench_bravo", "bench_charlie"]
    for n in names: open(os.path.join(d, n + ".txt"), "w").close()
    subprocess.Popen(["explorer.exe", d]); h = 0
    try:
        h = wait(lambda: next((h for h in tops() if title(h) == leaf and cls(h) == "CabinetWClass"), 0)); time.sleep(1); front(h)
        a.m.reset(); s = a.look(h); return all(n in s for n in names)
    finally:
        if h: u.PostMessageW(h, 0x10, 0, 0); time.sleep(0.4)
        shutil.rmtree(d, ignore_errors=True)
def chrome(url, ready):
    prof = tempfile.mkdtemp(prefix="cmp_prof_")
    p = subprocess.Popen([r"C:\Program Files\Google\Chrome\Application\chrome.exe", f"--user-data-dir={prof}", "--no-first-run", "--no-default-browser-check", "--window-position=20,10", "--window-size=1050,710", "--new-window", url])
    h = wait(lambda: next((h for h in tops() if cls(h) == "Chrome_WidgetWin_1" and ready in title(h) and pid(h) == p.pid), 0), 25)
    return p, h, prof
def chrome_stop(p, prof):
    subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True); time.sleep(0.4); shutil.rmtree(prof, ignore_errors=True)
def t_web(a):
    p, h, prof = chrome("file:///" + os.path.join(HERE, "web.html").replace("\\", "/"), "Cmp Web")
    try:
        time.sleep(2); front(h); time.sleep(0.5); a.m.reset(); s = a.look(h, True)
        for _ in range(3):          # a cold browser may show no page yet: look again, at the tool's own cost
            try: a.find(s, "edit", "Customer"); break
            except RuntimeError: pass
            time.sleep(0.5); s = a.look(h, True)
        a.type(a.find(s, "edit", "Customer"), "bench"); a.click(a.find(s, "check", "VIP")); a.click(a.find(s, "button", "Calculate"))
        time.sleep(0.4); a.again(h, True); return "Result bench true" in title(h)
    finally: chrome_stop(p, prof)
TASKS = {"notepad-type": t_notepad_type, "notepad-menu": t_notepad_menu, "form-submit": t_form, "wait-text": t_wait, "explorer-find": t_explorer, "web-form": t_web}

if __name__ == "__main__":
    names = sys.argv[1].split(","); runs = int(sys.argv[2]); sel = sys.argv[3].split(",") if len(sys.argv) > 3 else ["eyra", "eyra-lean", "wmcp", "wmcp-region"]
    # only the selected servers run: the two were seen to disturb each other in Chrome
    dummy = type("D", (), {"close": lambda s: None, "reset": lambda s: None})()
    em = Mcp(EYRA) if any(x.startswith("eyra") for x in sel) else dummy
    wm = Mcp(WMCP) if any(x.startswith("wmcp") for x in sel + sys.argv[4:]) else dummy
    A = {"eyra": Eyra(em, False), "eyra-lean": Eyra(em, True), "wmcp": Wmcp(wm, False), "wmcp-region": Wmcp(wm, True)}
    A = {k: v for k, v in A.items() if k in sel}
    out = open(os.path.join(HERE, os.environ.get("OUT", "results.jsonl")), "a", encoding="utf-8")
    try:
        for n in names:
            acc = {k: [] for k in A}
            for r in range(runs):
                order = list(A); c = r % len(order); order = order[c:] + order[:c]
                for k in order:
                    a = A[k]; a.m.reset(); err = ""
                    try: ok = bool(TASKS[n](a)); err = "" if ok else "end state wrong"
                    except Exception as e: ok = False; err = f"{type(e).__name__}: {e}"[:200]
                    row = dict(task=n, tool=k, run=r, ok=ok, calls=a.m.calls, tokens=a.m.chars // 4 + a.m.img, tool_s=round(a.m.tool_s, 3), err=err)
                    acc[k].append(row); out.write(json.dumps(row, ensure_ascii=False) + "\n"); out.flush()
            for k, v in acc.items():
                print(f"{n:14} {k:12} ok={sum(x['ok'] for x in v)}/{len(v)} calls={st.median(x['calls'] for x in v):g} tokens={st.median(x['tokens'] for x in v):g} tool_s={st.median(x['tool_s'] for x in v):.2f}  {'; '.join(sorted({x['err'] for x in v if x['err']}))}")
    finally: em.close(); wm.close()
