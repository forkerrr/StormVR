#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
StormVR na bandeja do Windows (tray): mostra o estado do SteamVR/celular e traz as opcoes do StormVR.

Roda o mesmo motor do stormvr_watcher.py (abre o SteamVR so quando o celular transmite) + um icone ao lado do relogio:
  verde = VR ativo | laranja = SteamVR aberto sem headset | azul = abrir sozinho DESLIGADO | cinza = SteamVR fechado.
So biblioteca padrao do Python 3 (ctypes). Uso:  pyw -3 stormvr_tray.py     Log: %LOCALAPPDATA%\\StormVR\\watcher.log
"""
import ctypes
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from collections import deque

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stormvr_watcher as W  # noqa: E402

IS_WIN = os.name == "nt"
HERE = os.path.dirname(os.path.abspath(__file__))
SECTION = "driver_stormvr"
TASK_NAME = "StormVR Watcher"
WEB_URL = "http://localhost:8787"

# ids do menu
ID_OPEN, ID_CLOSE, ID_AUTO, ID_NEEDPHONE, ID_WEB, ID_STARTUP, ID_LOGS, ID_QUIT = 1010, 1011, 1020, 1021, 1030, 1040, 1050, 1099
ID_ALLOWPRIMARY, ID_AUTOCLOSE = 1022, 1023


def appdir():
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(base, "StormVR")


# ----------------------------------------------------------------------------------------------- configuracao (steamvr.vrsettings)
def steam_path():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
            return winreg.QueryValueEx(k, "SteamPath")[0]
    except Exception:
        return r"C:\Program Files (x86)\Steam"


def vrsettings_path():
    return os.path.join(steam_path(), "config", "steamvr.vrsettings")


def read_bool(path, key, default):
    """Le driver_stormvr.<key> do steamvr.vrsettings (default se o arquivo/chave nao existir)."""
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            return bool(json.load(f).get(SECTION, {}).get(key, default))
    except (OSError, ValueError, AttributeError):
        return default


def write_bool(path, key, value):
    """Grava driver_stormvr.<key> no steamvr.vrsettings. SO com o SteamVR FECHADO (ele reescreve o arquivo ao sair).
    Arquivo ilegivel/invalido -> levanta erro e NAO mexe em nada. Faz uma copia de seguranca na primeira vez e troca o arquivo de forma atomica."""
    data = {}
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8-sig") as f:
            data = json.load(f)                                  # ValueError se estiver corrompido: nao escreve nada
        bak = path + ".stormvr-backup"
        if not os.path.exists(bak):
            shutil.copyfile(path, bak)
    data.setdefault(SECTION, {})[key] = bool(value)
    tmp = path + ".stormvr-tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=3)
    os.replace(tmp, path)


def read_need_phone(path):
    return read_bool(path, "hmd_need_phone", True)


def write_need_phone(path, value):
    write_bool(path, "hmd_need_phone", value)


def read_allow_primary(path):
    return read_bool(path, "hmd_allow_primary", False)


PREF_DEFAULTS = {"auto_close": True}


def load_prefs(path):
    """Preferencias so da bandeja (tray.json em %LOCALAPPDATA%\\StormVR)."""
    prefs = dict(PREF_DEFAULTS)
    try:
        with open(path, "r", encoding="utf-8") as f:
            prefs.update({k: v for k, v in json.load(f).items() if k in PREF_DEFAULTS})
    except (OSError, ValueError, AttributeError):
        pass
    return prefs


def save_prefs(path, prefs):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(prefs, f)
        os.replace(tmp, path)
        return True
    except OSError:
        return False


# ----------------------------------------------------------------------------------------------- status do driver (status.ini)
def read_status(path):
    """{'pid':..., 'mode': 'idle'|'vr'|'nohmd', 'phone': '0'|'1'|'2'} ou {} se nao existir."""
    out = {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                k, sep, v = line.strip().partition("=")
                if sep:
                    out[k] = v
    except OSError:
        pass
    return out


def describe(steamvr_up, status, watcher_phone, paused, waiting=None):
    """(linha_steamvr, linha_celular, estado_do_icone) a partir do que se sabe agora."""
    if not steamvr_up:
        if waiting == "monitor":
            return "SteamVR: fechado", "Celular transmitindo, aguardando monitor virtual", "paused" if paused else "idle"
        phone = "Celular: transmitindo" if watcher_phone else "Celular: aguardando"
        return "SteamVR: fechado", phone, ("paused" if paused else "closed")
    mode, ph = status.get("mode"), status.get("phone")
    if mode == "vr":
        phone = {"1": "Celular: transmitindo", "2": "Celular: sem sinal"}.get(ph, "Celular: aguardando")
        return "SteamVR: aberto, VR ativo", phone, "vr"
    if mode == "idle":
        if status.get("reason") == "monitor":
            return "SteamVR: aberto, sem headset", "Sem monitor virtual (inicie o stream do Apollo)", "idle"
        return "SteamVR: aberto, sem headset", "Celular: nao conectado", "idle"
    if mode == "nohmd":
        return "SteamVR: aberto, headset desligado", "Celular: --", "idle"
    return "SteamVR: aberto", "Celular: --", "idle"


class IdleCloser:
    """Decide quando fechar um SteamVR que ninguem usa (some a presenca 'SteamVR' do Discord e o consumo).
    Fecha quando (1) o StormVR esta ocioso (sem celular / sem monitor virtual) E nao ha vrcompositor rodando (ou seja, nenhum OUTRO headset
    esta em uso: quem usa Index/Quest nunca e afetado), por IDLE_SECS; ou (2) o VR do StormVR esta com o celular sem sinal por LOST_SECS."""
    IDLE_SECS, LOST_SECS, COOLDOWN = 15.0, 120.0, 60.0

    def __init__(self):
        self.idle_since = None
        self.lost_since = None
        self.last_close = -1e9

    def reset(self):
        self.idle_since = self.lost_since = None

    def update(self, now, steamvr_up, mode, phone, compositor_up, enabled):
        if not (enabled and steamvr_up):
            self.reset()
            return False
        if now - self.last_close < self.COOLDOWN:
            return False
        if mode == "idle" and not compositor_up:
            if self.idle_since is None:
                self.idle_since = now
            if now - self.idle_since >= self.IDLE_SECS:
                self.last_close = now; self.reset()
                return True
        else:
            self.idle_since = None
        if mode == "vr" and phone == "2":
            if self.lost_since is None:
                self.lost_since = now
            if now - self.lost_since >= self.LOST_SECS:
                self.last_close = now; self.reset()
                return True
        else:
            self.lost_since = None
        return False


def menu_model(s):
    """Modelo do menu (independente do Windows). s: dict com steamvr_up, mode, line1, line2, paused, need_phone, autostart."""
    up = s["steamvr_up"]
    items = [
        {"kind": "item", "id": 0, "label": s["line1"], "enabled": False},
        {"kind": "item", "id": 0, "label": s["line2"], "enabled": False},
        {"kind": "sep"},
        {"kind": "item", "id": ID_CLOSE if up else ID_OPEN, "label": "Fechar SteamVR" if up else "Abrir SteamVR agora", "enabled": True},
        {"kind": "item", "id": ID_AUTO, "label": "Abrir o SteamVR sozinho quando o celular conectar", "enabled": True,
         "checked": not s["paused"]},
        {"kind": "item", "id": ID_AUTOCLOSE, "label": "Fechar o SteamVR sozinho quando não estiver em uso", "enabled": True,
         "checked": s.get("auto_close", True)},
        {"kind": "sep"},
        {"kind": "item", "id": ID_NEEDPHONE, "enabled": not up, "checked": s["need_phone"],
         "label": "Só criar o headset com o celular conectado" + ("" if not up else "  (feche o SteamVR para mudar)")},
        {"kind": "item", "id": ID_ALLOWPRIMARY, "enabled": not up, "checked": s.get("allow_primary", False),
         "label": "Usar o monitor principal se não houver monitor virtual" + ("" if not up else "  (feche o SteamVR para mudar)")},
        {"kind": "item", "id": ID_WEB, "label": "Abrir painel WEB no navegador", "enabled": bool(up and s.get("mode") in ("vr", "nohmd"))},
        {"kind": "sep"},
        {"kind": "item", "id": ID_STARTUP, "label": "Iniciar com o Windows", "enabled": True, "checked": s["autostart"]},
        {"kind": "item", "id": ID_LOGS, "label": "Abrir pasta de logs", "enabled": True},
        {"kind": "sep"},
        {"kind": "item", "id": ID_QUIT, "label": "Sair", "enabled": True},
    ]
    return items


# ----------------------------------------------------------------------------------------------- acoes (Windows)
def _run_hidden(cmd, timeout=20):
    flags = 0x08000000 if IS_WIN else 0                      # CREATE_NO_WINDOW
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, creationflags=flags)


RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE = "StormVR"


def autostart_command():
    """Comando que o Windows executa no logon: pythonw (sem janela) + este script (a bandeja)."""
    exe = sys.executable or "pythonw.exe"
    pyw = os.path.join(os.path.dirname(exe), "pythonw.exe")
    if os.path.basename(exe).lower() == "python.exe" and os.path.exists(pyw):
        exe = pyw
    return '"%s" "%s"' % (exe, os.path.abspath(__file__))


def autostart_enabled():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, RUN_VALUE)
            return True
    except Exception:
        return False


def autostart_set(on):
    try:
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            if on:
                winreg.SetValueEx(k, RUN_VALUE, 0, winreg.REG_SZ, autostart_command())
            else:
                try:
                    winreg.DeleteValue(k, RUN_VALUE)
                except FileNotFoundError:
                    pass
        try:                                   # versoes antigas usavam uma tarefa agendada: remove para nao iniciar em dobro
            _run_hidden(["schtasks", "/delete", "/tn", TASK_NAME, "/f"])
        except (OSError, subprocess.SubprocessError):
            pass
        return True
    except Exception:
        return False


def close_steamvr(probe, log):
    """Pede para o SteamVR fechar (fechar a janela de status encerra o servidor); se nao fechar em 15 s, forca."""
    log("Fechando o SteamVR (pedido pela bandeja)")
    try:
        _run_hidden(["taskkill", "/IM", "vrmonitor.exe"])
        for _ in range(15):
            if not probe.up(force=True):
                log("SteamVR fechou normalmente")
                return True
            time.sleep(1.0)
        log("SteamVR nao fechou em 15 s: forcando")
        for name in ("vrserver.exe", "vrcompositor.exe", "vrmonitor.exe", "vrdashboard.exe", "vrwebhelper.exe"):
            _run_hidden(["taskkill", "/F", "/IM", name])
        return True
    except (OSError, subprocess.SubprocessError) as e:
        log("Falha ao fechar o SteamVR: %s" % e)
        return False


def default_hooks(watcher, log):
    return {
        "settings_path": vrsettings_path,
        "status_path": lambda: os.path.join(appdir(), "status.ini"),
        "prefs_path": lambda: os.path.join(appdir(), "tray.json"),
        "autostart_get": autostart_enabled,
        "autostart_set": autostart_set,
        "open_steamvr": watcher.launch_now,
        "close_steamvr": lambda: threading.Thread(target=close_steamvr, args=(watcher.probe, log), daemon=True).start(),
        "open_url": lambda u: os.startfile(u) if IS_WIN else None,
        "open_dir": lambda p: os.startfile(p) if IS_WIN else None,
    }


# ----------------------------------------------------------------------------------------------- Win32 (ctypes)
if IS_WIN:
    from ctypes import wintypes as wt

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
    shell32 = ctypes.WinDLL("shell32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    LRESULT = ctypes.c_ssize_t
    WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)

    class WNDCLASSW(ctypes.Structure):
        _fields_ = [("style", wt.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
                    ("hInstance", wt.HINSTANCE), ("hIcon", wt.HICON), ("hCursor", wt.HICON), ("hbrBackground", wt.HBRUSH),
                    ("lpszMenuName", wt.LPCWSTR), ("lpszClassName", wt.LPCWSTR)]

    class GUID(ctypes.Structure):
        _fields_ = [("Data1", wt.DWORD), ("Data2", wt.WORD), ("Data3", wt.WORD), ("Data4", ctypes.c_ubyte * 8)]

    class NOTIFYICONDATAW(ctypes.Structure):
        _fields_ = [("cbSize", wt.DWORD), ("hWnd", wt.HWND), ("uID", wt.UINT), ("uFlags", wt.UINT), ("uCallbackMessage", wt.UINT),
                    ("hIcon", wt.HICON), ("szTip", wt.WCHAR * 128), ("dwState", wt.DWORD), ("dwStateMask", wt.DWORD),
                    ("szInfo", wt.WCHAR * 256), ("uVersion", wt.UINT), ("szInfoTitle", wt.WCHAR * 64), ("dwInfoFlags", wt.DWORD),
                    ("guidItem", GUID), ("hBalloonIcon", wt.HICON)]

    class ICONINFO(ctypes.Structure):
        _fields_ = [("fIcon", wt.BOOL), ("xHotspot", wt.DWORD), ("yHotspot", wt.DWORD), ("hbmMask", wt.HBITMAP), ("hbmColor", wt.HBITMAP)]

    user32.DefWindowProcW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
    user32.DefWindowProcW.restype = LRESULT
    user32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
    user32.RegisterClassW.restype = wt.ATOM
    user32.UnregisterClassW.argtypes = [wt.LPCWSTR, wt.HINSTANCE]
    user32.CreateWindowExW.argtypes = [wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                       wt.HWND, wt.HMENU, wt.HINSTANCE, wt.LPVOID]
    user32.CreateWindowExW.restype = wt.HWND
    user32.DestroyWindow.argtypes = [wt.HWND]
    user32.GetMessageW.argtypes = [ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT]
    user32.GetMessageW.restype = wt.BOOL
    user32.TranslateMessage.argtypes = [ctypes.POINTER(wt.MSG)]
    user32.DispatchMessageW.argtypes = [ctypes.POINTER(wt.MSG)]
    user32.DispatchMessageW.restype = LRESULT
    user32.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
    user32.PostMessageW.restype = wt.BOOL
    user32.PostQuitMessage.argtypes = [ctypes.c_int]
    user32.SetTimer.argtypes = [wt.HWND, ctypes.c_size_t, wt.UINT, ctypes.c_void_p]
    user32.SetTimer.restype = ctypes.c_size_t
    user32.KillTimer.argtypes = [wt.HWND, ctypes.c_size_t]
    user32.CreatePopupMenu.restype = wt.HMENU
    user32.AppendMenuW.argtypes = [wt.HMENU, wt.UINT, ctypes.c_size_t, wt.LPCWSTR]
    user32.AppendMenuW.restype = wt.BOOL
    user32.DestroyMenu.argtypes = [wt.HMENU]
    user32.GetMenuItemCount.argtypes = [wt.HMENU]
    user32.GetMenuItemCount.restype = ctypes.c_int
    user32.TrackPopupMenu.argtypes = [wt.HMENU, wt.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.HWND, ctypes.c_void_p]
    user32.TrackPopupMenu.restype = wt.UINT
    user32.GetCursorPos.argtypes = [ctypes.POINTER(wt.POINT)]
    user32.SetForegroundWindow.argtypes = [wt.HWND]
    user32.RegisterWindowMessageW.argtypes = [wt.LPCWSTR]
    user32.RegisterWindowMessageW.restype = wt.UINT
    user32.CreateIconIndirect.argtypes = [ctypes.POINTER(ICONINFO)]
    user32.CreateIconIndirect.restype = wt.HICON
    user32.DestroyIcon.argtypes = [wt.HICON]
    gdi32.CreateBitmap.argtypes = [ctypes.c_int, ctypes.c_int, wt.UINT, wt.UINT, ctypes.c_void_p]
    gdi32.CreateBitmap.restype = wt.HBITMAP
    gdi32.DeleteObject.argtypes = [wt.HGDIOBJ]
    shell32.Shell_NotifyIconW.argtypes = [wt.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]
    shell32.Shell_NotifyIconW.restype = wt.BOOL
    kernel32.GetModuleHandleW.argtypes = [wt.LPCWSTR]
    kernel32.GetModuleHandleW.restype = wt.HMODULE

    WM_DESTROY, WM_CLOSE, WM_COMMAND, WM_TIMER, WM_NULL, WM_APP = 0x0002, 0x0010, 0x0111, 0x0113, 0x0000, 0x8000
    WM_LBUTTONUP, WM_RBUTTONUP = 0x0202, 0x0205
    WM_TRAYICON, WM_NOTIFYQ = WM_APP + 1, WM_APP + 2
    NIM_ADD, NIM_MODIFY, NIM_DELETE = 0, 1, 2
    NIF_MESSAGE, NIF_ICON, NIF_TIP, NIF_INFO = 0x1, 0x2, 0x4, 0x10
    MF_STRING, MF_GRAYED, MF_CHECKED, MF_SEPARATOR = 0x0, 0x1, 0x8, 0x800
    TPM_RIGHTALIGN, TPM_BOTTOMALIGN, TPM_RIGHTBUTTON, TPM_RETURNCMD = 0x8, 0x20, 0x2, 0x100

    ICON_COLORS = {"vr": (46, 160, 67), "idle": (232, 140, 30), "paused": (60, 120, 220), "closed": (128, 128, 128)}

    def make_icon(rgb):
        """Icone 32x32 (circulo colorido com 'oculos de VR'). Devolve um HICON; quem chama destroi com DestroyIcon."""
        n = 32
        px = bytearray(n * n * 4)                              # BGRA, transparente
        def put(x, y, r, g, b):
            i = (y * n + x) * 4
            px[i:i + 4] = bytes((b, g, r, 255))
        r0, g0, b0 = rgb
        for y in range(n):
            for x in range(n):
                d2 = (x - 15.5) ** 2 + (y - 15.5) ** 2
                if d2 <= 15.2 ** 2:
                    ring = d2 > 13.2 ** 2
                    put(x, y, *( (r0 * 6 // 10, g0 * 6 // 10, b0 * 6 // 10) if ring else (r0, g0, b0) ))
        for y in range(12, 21):                                # visor branco
            for x in range(6, 26):
                put(x, y, 255, 255, 255)
        for cx in (12, 20):                                    # "olhos"
            for y in range(13, 20):
                for x in range(cx - 3, cx + 4):
                    if (x - cx) ** 2 + (y - 16) ** 2 <= 9:
                        put(x, y, 30, 30, 30)
        color = gdi32.CreateBitmap(n, n, 1, 32, (ctypes.c_ubyte * len(px)).from_buffer(px))
        mask = gdi32.CreateBitmap(n, n, 1, 1, (ctypes.c_ubyte * (n * 4))())
        ii = ICONINFO(True, 0, 0, mask, color)
        hicon = user32.CreateIconIndirect(ctypes.byref(ii))
        gdi32.DeleteObject(color)
        gdi32.DeleteObject(mask)
        return hicon

    _class_seq = [0]

    class TrayApp:
        """Janela escondida + icone da bandeja. Tudo (janela, menu, icone) vive na thread que chama run()."""

        def __init__(self, watcher, log, hooks=None):
            self.w, self.log = watcher, log
            self.h = hooks or default_hooks(watcher, log)
            self.hwnd = None
            self.ready = threading.Event()
            self.icons = {}
            self.cur_state = None
            self.cur_tip = None
            self.icon_added = False
            self.notes = deque()
            self.lock = threading.Lock()
            self.prefs = load_prefs(self.h["prefs_path"]())
            self.closer = IdleCloser()
            self.comp_probe = W.ProcessProbe("vrcompositor.exe", 2.0)
            self._proc = WNDPROC(self._wndproc)                # referencia viva (senao o GC derruba o callback)

        # --- estado
        def snapshot(self, full=False):
            """Leve (usado a cada 2 s): so o que a bandeja precisa para o icone. full=True (so ao abrir o menu) tambem le o
            steamvr.vrsettings e consulta o inicio automatico (a chave Run) - nunca no ciclo periodico."""
            up = bool(self.w.probe.up())
            st = read_status(self.h["status_path"]()) if up else {}
            l1, l2, icon = describe(up, st, self.w.phone_recent(), self.w.paused, self.w.waiting)
            snap = {"steamvr_up": up, "mode": st.get("mode"), "phone": st.get("phone"), "line1": l1, "line2": l2, "icon": icon,
                    "paused": self.w.paused, "auto_close": self.prefs.get("auto_close", True)}
            if full:
                path = self.h["settings_path"]()
                snap["need_phone"] = read_need_phone(path)
                snap["allow_primary"] = read_allow_primary(path)
                snap["autostart"] = bool(self.h["autostart_get"]())
            return snap

        def check_idle(self, s):
            """Fecha o SteamVR que ninguem usa (so a cada 2 s, junto com o refresh do icone)."""
            try:
                comp = bool((self.h.get("compositor_up") or self.comp_probe.up)()) if s["steamvr_up"] else False
                if self.closer.update(time.monotonic(), s["steamvr_up"], s["mode"], s.get("phone"), comp, s["auto_close"]):
                    self.log("SteamVR sem uso (%s): fechando sozinho" % s["mode"])
                    self.notify("StormVR", "SteamVR fechado: não estava em uso")
                    self.h["close_steamvr"]()
            except Exception as e:
                self.log("Erro ao checar o SteamVR sem uso: %s" % e)

        # --- icone
        def _icon(self, state):
            if state not in self.icons:
                self.icons[state] = make_icon(ICON_COLORS[state])
            return self.icons[state]

        def _nid(self, flags, tip=None):
            nid = NOTIFYICONDATAW()
            nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
            nid.hWnd, nid.uID, nid.uFlags, nid.uCallbackMessage = self.hwnd, 1, flags, WM_TRAYICON
            if tip is not None:
                nid.szTip = tip[:127]
            return nid

        def refresh(self, force=False):
            s = self.snapshot()
            tip = "StormVR - " + s["line1"].replace("SteamVR: ", "")
            if not force and self.icon_added and s["icon"] == self.cur_state and tip == self.cur_tip:
                return s
            nid = self._nid(NIF_MESSAGE | NIF_ICON | NIF_TIP, tip)
            nid.hIcon = self._icon(s["icon"])
            ok = shell32.Shell_NotifyIconW(NIM_MODIFY if self.icon_added else NIM_ADD, ctypes.byref(nid))
            if not ok and self.icon_added:                     # explorer reiniciou: adiciona de novo
                ok = shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid))
            if ok:
                self.icon_added, self.cur_state, self.cur_tip = True, s["icon"], tip
            elif not getattr(self, "_warned", False):
                self._warned = True
                self.log("Nao consegui colocar o icone na bandeja (sem explorer?); tento de novo a cada 2 s")
            return s

        def notify(self, title, text):
            """Pode ser chamado de qualquer thread: enfileira e acorda a janela."""
            with self.lock:
                self.notes.append((title, text))
            if self.hwnd:
                user32.PostMessageW(self.hwnd, WM_NOTIFYQ, 0, 0)

        def _flush_notes(self):
            while True:
                with self.lock:
                    if not self.notes:
                        return
                    title, text = self.notes.popleft()
                nid = self._nid(NIF_INFO)
                nid.szInfoTitle, nid.szInfo, nid.dwInfoFlags = title[:63], text[:255], 1
                shell32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(nid))

        # --- menu
        def build_hmenu(self, model):
            hm = user32.CreatePopupMenu()
            for it in model:
                if it["kind"] == "sep":
                    user32.AppendMenuW(hm, MF_SEPARATOR, 0, None)
                    continue
                flags = MF_STRING | (0 if it.get("enabled", True) else MF_GRAYED) | (MF_CHECKED if it.get("checked") else 0)
                user32.AppendMenuW(hm, flags, it["id"], it["label"])
            return hm

        def show_menu(self):
            s = self.snapshot(full=True)
            hm = self.build_hmenu(menu_model(s))
            pt = wt.POINT()
            user32.GetCursorPos(ctypes.byref(pt))
            user32.SetForegroundWindow(self.hwnd)               # sem isso o menu nao fecha ao clicar fora
            cmd = user32.TrackPopupMenu(hm, TPM_RIGHTALIGN | TPM_BOTTOMALIGN | TPM_RIGHTBUTTON | TPM_RETURNCMD, pt.x, pt.y, 0, self.hwnd, None)
            user32.PostMessageW(self.hwnd, WM_NULL, 0, 0)
            user32.DestroyMenu(hm)
            if cmd:
                self.handle(cmd)

        # --- comandos
        def handle(self, cmd):
            try:
                if cmd == ID_OPEN:
                    self.h["open_steamvr"]()
                elif cmd == ID_CLOSE:
                    self.h["close_steamvr"]()
                elif cmd == ID_AUTO:
                    self.w.paused = not self.w.paused
                    self.log("Abrir o SteamVR sozinho: %s" % ("DESLIGADO" if self.w.paused else "ligado"))
                elif cmd == ID_NEEDPHONE:
                    s = self.snapshot()
                    if s["steamvr_up"]:
                        return
                    path = self.h["settings_path"]()
                    write_need_phone(path, not read_need_phone(path))
                    self.log("hmd_need_phone = %s (vale no proximo inicio do SteamVR)" % read_need_phone(path))
                elif cmd == ID_AUTOCLOSE:
                    self.prefs["auto_close"] = not self.prefs.get("auto_close", True)
                    save_prefs(self.h["prefs_path"](), self.prefs)
                    self.closer.reset()
                    self.log("Fechar o SteamVR sozinho quando nao estiver em uso: %s" % ("ligado" if self.prefs["auto_close"] else "DESLIGADO"))
                elif cmd == ID_ALLOWPRIMARY:
                    if self.snapshot()["steamvr_up"]:
                        return
                    path = self.h["settings_path"]()
                    write_bool(path, "hmd_allow_primary", not read_allow_primary(path))
                    self.log("hmd_allow_primary = %s (vale na proxima abertura do SteamVR)" % read_allow_primary(path))
                elif cmd == ID_WEB:
                    self.h["open_url"](WEB_URL)
                elif cmd == ID_STARTUP:
                    cur = bool(self.h["autostart_get"]())
                    ok = self.h["autostart_set"](not cur)
                    self.log("Iniciar com o Windows: %s%s" % ("ligado" if not cur else "desligado", "" if ok else " (FALHOU)"))
                elif cmd == ID_LOGS:
                    d = appdir(); os.makedirs(d, exist_ok=True)
                    self.h["open_dir"](d)
                elif cmd == ID_QUIT:
                    user32.DestroyWindow(self.hwnd)
            except Exception as e:                              # nunca derruba a bandeja por causa de um comando
                self.log("Erro no comando %s: %s" % (cmd, e))
            self.refresh()

        # --- janela
        def _wndproc(self, hwnd, msg, wparam, lparam):
            try:
                if msg == WM_TRAYICON:
                    if (lparam & 0xFFFF) in (WM_RBUTTONUP, WM_LBUTTONUP):
                        self.show_menu()
                    return 0
                if msg == WM_TIMER:
                    self.check_idle(self.refresh())
                    return 0
                if msg == WM_NOTIFYQ:
                    self._flush_notes()
                    return 0
                if msg == self._taskbar_created:
                    self.icon_added = False
                    self.refresh(force=True)
                    return 0
                if msg == WM_COMMAND:
                    self.handle(wparam & 0xFFFF)
                    return 0
                if msg == WM_CLOSE:
                    user32.DestroyWindow(hwnd)
                    return 0
                if msg == WM_DESTROY:
                    user32.KillTimer(hwnd, 1)
                    if self.icon_added:
                        shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(self._nid(0)))
                        self.icon_added = False
                    user32.PostQuitMessage(0)
                    return 0
            except Exception as e:
                self.log("Erro na janela da bandeja: %s" % e)
            return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

        def run(self):
            _class_seq[0] += 1
            cls = "StormVRTray%d_%d" % (os.getpid(), _class_seq[0])
            hinst = kernel32.GetModuleHandleW(None)
            self._taskbar_created = user32.RegisterWindowMessageW("TaskbarCreated")
            wc = WNDCLASSW()
            wc.lpfnWndProc, wc.hInstance, wc.lpszClassName = self._proc, hinst, cls
            if not user32.RegisterClassW(ctypes.byref(wc)):
                raise OSError("RegisterClassW falhou (%d)" % ctypes.get_last_error())
            try:
                self.hwnd = user32.CreateWindowExW(0, cls, "StormVR", 0, 0, 0, 0, 0, None, None, hinst, None)
                if not self.hwnd:
                    raise OSError("CreateWindowExW falhou (%d)" % ctypes.get_last_error())
                self.refresh(force=True)
                user32.SetTimer(self.hwnd, 1, 2000, None)
                self.ready.set()
                msg = wt.MSG()
                while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                    user32.TranslateMessage(ctypes.byref(msg))
                    user32.DispatchMessageW(ctypes.byref(msg))
            finally:
                self.ready.set()
                for h in self.icons.values():                   # sem vazamento de objetos GDI
                    user32.DestroyIcon(h)
                self.icons.clear()
                user32.UnregisterClassW(cls, hinst)
                self.hwnd = None


def main():
    if not IS_WIN:
        print("A bandeja so funciona no Windows. No Linux use stormvr_watcher.py.")
        return 1
    args = W.parse_args([])
    log = W.Log(False)
    lock = W.single_instance()
    if lock is None:
        log("Ja existe um StormVR (bandeja/watcher) rodando; saindo")
        return 0
    log("StormVR (bandeja) iniciado")
    watcher = W.Watcher(args, log)
    # so abre o SteamVR quando o headset poderia ser criado: monitor virtual presente (ou uso do monitor principal autorizado)
    watcher.ready_check = lambda: W.has_virtual_monitor() or read_allow_primary(vrsettings_path())
    app = TrayApp(watcher, log)
    watcher.on_launch = lambda ip: app.notify("StormVR", "Celular conectado (%s): abrindo o SteamVR" % ip)
    watcher.start()
    discovery = W.DiscoveryResponder(log)          # o app do celular acha este PC sozinho (sem digitar o IP)
    discovery.start()
    try:
        app.run()
    finally:
        discovery.stop()
        watcher.stop()
        lock.close()
        log("StormVR (bandeja) encerrado")
    return 0


if __name__ == "__main__":
    sys.exit(main())
