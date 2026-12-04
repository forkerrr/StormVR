#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Teste da bandeja (watcher/stormvr_tray.py).
Parte A (qualquer sistema): ler/gravar steamvr.vrsettings, status.ini, textos de estado e o modelo do menu.
Parte B (so Windows): janela escondida + icone + menu de verdade, comandos por WM_COMMAND, saida limpa e contagem de objetos GDI (vazamento).
Uso:  python tests/test_tray.py     (codigo de saida 0 = tudo certo)"""
import json, os, shutil, sys, tempfile, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "watcher"))
import stormvr_watcher as W   # noqa: E402
import stormvr_tray as T      # noqa: E402

results = []
def check(name, cond):
    results.append(bool(cond)); print(("PASS  " if cond else "FAIL  ") + name, flush=True)

tmp = tempfile.mkdtemp(prefix="stormvr_tray_")

# ------------------------------------------------------------------ A1: steamvr.vrsettings
vs = os.path.join(tmp, "steamvr.vrsettings")
orig = {"steamvr": {"activateMultipleDrivers": True, "x": 1}, "driver_stormvr": {"hmd_enabled": True, "fov": 90.5}}
with open(vs, "w", encoding="utf-8") as f: json.dump(orig, f, indent=3)
check("sem a chave, hmd_need_phone vale o padrao (ligado)", T.read_need_phone(vs) is True)
T.write_need_phone(vs, False)
check("gravou hmd_need_phone=false", T.read_need_phone(vs) is False)
data = json.load(open(vs, encoding="utf-8"))
check("preservou as outras configuracoes (steamvr e driver_stormvr)", data["steamvr"] == orig["steamvr"] and data["driver_stormvr"]["fov"] == 90.5 and data["driver_stormvr"]["hmd_enabled"] is True)
check("criou copia de seguranca do arquivo original", json.load(open(vs + ".stormvr-backup", encoding="utf-8")) == orig)
T.write_need_phone(vs, True)
check("gravou hmd_need_phone=true de volta", T.read_need_phone(vs) is True)
check("copia de seguranca NAO e sobrescrita na 2a vez", json.load(open(vs + ".stormvr-backup", encoding="utf-8")) == orig)
check("nao sobra arquivo temporario", not os.path.exists(vs + ".stormvr-tmp"))
bad = os.path.join(tmp, "bad.vrsettings")
with open(bad, "w") as f: f.write("{ isso nao e json")
try: T.write_need_phone(bad, False); raised = False
except ValueError: raised = True
check("arquivo corrompido: levanta erro e NAO altera nada", raised and open(bad).read() == "{ isso nao e json")
new = os.path.join(tmp, "novo.vrsettings")
T.write_need_phone(new, False)
check("arquivo inexistente: cria so com a secao do StormVR", json.load(open(new, encoding="utf-8")) == {"driver_stormvr": {"hmd_need_phone": False}})

# ------------------------------------------------------------------ A2: status.ini
st = os.path.join(tmp, "status.ini")
check("status.ini ausente -> {}", T.read_status(st) == {})
with open(st, "w") as f: f.write("pid=123\nmode=vr\nphone=1\n")
check("status.ini lido", T.read_status(st) == {"pid": "123", "mode": "vr", "phone": "1"})

# ------------------------------------------------------------------ A3: textos e icone por estado
check("fechado, celular aguardando -> icone cinza", T.describe(False, {}, False, False) == ("SteamVR: fechado", "Celular: aguardando", "closed"))
check("fechado + celular transmitindo (watcher viu pacotes)", T.describe(False, {}, True, False)[1] == "Celular: transmitindo")
check("fechado + pausado -> icone azul", T.describe(False, {}, False, True)[2] == "paused")
check("VR ativo com celular -> verde", T.describe(True, {"mode": "vr", "phone": "1"}, False, False) == ("SteamVR: aberto, VR ativo", "Celular: transmitindo", "vr"))
check("VR ativo sem sinal do celular", T.describe(True, {"mode": "vr", "phone": "2"}, False, False)[1] == "Celular: sem sinal")
check("sessao ociosa (sem celular) -> laranja", T.describe(True, {"mode": "idle", "phone": "0"}, False, False) == ("SteamVR: aberto, sem headset", "Celular: nao conectado", "idle"))
check("SteamVR aberto sem status do driver -> laranja", T.describe(True, {}, False, False)[2] == "idle")

# ------------------------------------------------------------------ A4: modelo do menu
def model(**kw):
    s = {"steamvr_up": False, "mode": None, "line1": "L1", "line2": "L2", "paused": False, "need_phone": True, "autostart": False}
    s.update(kw); return T.menu_model(s)
def item(m, i): return [x for x in m if x.get("id") == i][0]
m = model()
check("menu fechado: 'Abrir SteamVR agora' (e nao 'Fechar')", any(x.get("id") == T.ID_OPEN for x in m) and not any(x.get("id") == T.ID_CLOSE for x in m))
check("menu: 'abrir sozinho' marcado quando nao pausado", item(m, T.ID_AUTO)["checked"] is True)
check("menu: 'so criar headset com celular' habilitado e marcado com o SteamVR fechado", item(m, T.ID_NEEDPHONE)["enabled"] and item(m, T.ID_NEEDPHONE)["checked"])
check("menu: painel WEB desabilitado com o SteamVR fechado", not item(m, T.ID_WEB)["enabled"])
m = model(steamvr_up=True, mode="vr", paused=True, need_phone=False, autostart=True)
check("menu aberto: 'Fechar SteamVR'", any(x.get("id") == T.ID_CLOSE for x in m) and not any(x.get("id") == T.ID_OPEN for x in m))
check("menu: 'abrir sozinho' desmarcado quando pausado", item(m, T.ID_AUTO)["checked"] is False)
check("menu: trocar hmd_need_phone fica desabilitado com o SteamVR aberto", not item(m, T.ID_NEEDPHONE)["enabled"])
check("menu: painel WEB habilitado em sessao de VR", item(m, T.ID_WEB)["enabled"])
check("menu: 'Iniciar com o Windows' reflete o estado", item(m, T.ID_STARTUP)["checked"] is True)
check("menu: painel WEB desabilitado em sessao ociosa", not item(model(steamvr_up=True, mode="idle"), T.ID_WEB)["enabled"])
ids = [x["id"] for x in m if x["kind"] == "item" and x["id"]]
check("menu: ids unicos", len(ids) == len(set(ids)))

# ------------------------------------------------------------------ B: Windows de verdade
if T.IS_WIN:
    import ctypes
    from ctypes import wintypes as wt
    u32 = ctypes.WinDLL("user32", use_last_error=True)
    k32 = ctypes.WinDLL("kernel32")
    k32.GetCurrentProcess.restype = wt.HANDLE
    u32.GetGuiResources.argtypes = [wt.HANDLE, wt.DWORD]; u32.GetGuiResources.restype = wt.DWORD
    def gdi_user_objects():
        h = k32.GetCurrentProcess(); return u32.GetGuiResources(h, 0), u32.GetGuiResources(h, 1)   # GDI, USER

    # inicio com o Windows de verdade (chave Run do usuario), com um nome de teste para nao mexer no real
    T.RUN_VALUE = "StormVR-teste-ci"
    check("inicio com o Windows comeca desligado", not T.autostart_enabled())
    check("liga: grava a chave Run do usuario", T.autostart_set(True) and T.autostart_enabled())
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, T.RUN_KEY) as _k: _cmd = winreg.QueryValueEx(_k, T.RUN_VALUE)[0]
    check("comando gravado usa pythonw (sem janela) e o script da bandeja", "pythonw.exe" in _cmd.lower() and "stormvr_tray.py" in _cmd)
    check("desliga: remove a chave", T.autostart_set(False) and not T.autostart_enabled())
    check("desligar de novo (ja desligado) nao da erro", T.autostart_set(False) is True)

    calls = []
    status_path = os.path.join(tmp, "status_b.ini")
    hooks = {"settings_path": lambda: vs, "status_path": lambda: status_path, "autostart_get": lambda: False,
             "autostart_set": lambda on: calls.append(("autostart", on)) or True,
             "open_steamvr": lambda: calls.append("open"), "close_steamvr": lambda: calls.append("close"),
             "open_url": lambda u: calls.append(("url", u)), "open_dir": lambda p: calls.append(("dir", p))}
    logs = []
    args = W.parse_args(["--proc", "stormvr_processo_que_nao_existe.exe"])
    watcher = W.Watcher(args, lambda m: logs.append(m))           # nao inicia a thread: so o estado
    app = T.TrayApp(watcher, lambda m: logs.append(m), hooks)

    g0, usr0 = gdi_user_objects()
    th = threading.Thread(target=app.run, daemon=True); th.start()
    check("janela da bandeja criada", app.ready.wait(15) and app.hwnd)
    print("  (icone na bandeja adicionado: %s - sem explorer no servidor de CI isso pode ser False)" % app.icon_added)
    hwnd = app.hwnd

    for state in ("vr", "idle", "paused", "closed"):
        check("icone '%s' criado (HICON valido)" % state, bool(app._icon(state)))
    hm = app.build_hmenu(model(steamvr_up=True, mode="vr"))
    n_expected = len(model(steamvr_up=True, mode="vr"))
    check("menu do Windows montado com %d entradas" % n_expected, u32.GetMenuItemCount(hm) == n_expected)
    u32.DestroyMenu(hm)

    def post(cmd): u32.PostMessageW(hwnd, T.WM_COMMAND, cmd, 0)
    def wait_for(cond, t=5):
        t0 = time.time()
        while time.time() - t0 < t:
            if cond(): return True
            time.sleep(0.05)
        return cond()
    post(T.ID_AUTO);  check("comando 'abrir sozinho' pausa o watcher", wait_for(lambda: watcher.paused is True))
    post(T.ID_AUTO);  check("e liga de novo", wait_for(lambda: watcher.paused is False))
    post(T.ID_OPEN);  check("comando 'abrir SteamVR agora' chama a acao", wait_for(lambda: "open" in calls))
    post(T.ID_CLOSE); check("comando 'fechar SteamVR' chama a acao", wait_for(lambda: "close" in calls))
    post(T.ID_WEB);   check("comando 'painel WEB' abre %s" % T.WEB_URL, wait_for(lambda: ("url", T.WEB_URL) in calls))
    post(T.ID_STARTUP); check("comando 'iniciar com o Windows' liga (estava desligado)", wait_for(lambda: ("autostart", True) in calls))
    post(T.ID_LOGS);  check("comando 'pasta de logs' abre uma pasta", wait_for(lambda: any(isinstance(c, tuple) and c[0] == "dir" for c in calls)))
    before = T.read_need_phone(vs)
    post(T.ID_NEEDPHONE); check("comando 'so criar headset com celular' inverte a opcao no arquivo", wait_for(lambda: T.read_need_phone(vs) is (not before)))
    app.notify("StormVR", "teste de aviso"); time.sleep(0.3)
    check("aviso (balao) enfileirado sem erro", not any("Erro" in l for l in logs))
    post(0xFFFF)  # comando desconhecido: nao pode derrubar a bandeja
    time.sleep(0.2); check("comando desconhecido nao derruba a bandeja", th.is_alive())

    u32.PostMessageW(hwnd, T.WM_COMMAND, T.ID_QUIT, 0)
    th.join(8)
    check("'Sair' encerra a bandeja limpo (thread termina)", not th.is_alive())
    time.sleep(0.3)
    g1, usr1 = gdi_user_objects()
    print("  (objetos GDI: %d -> %d | USER: %d -> %d apos o 1o ciclo: inclui a inicializacao unica da GUI do processo)" % (g0, g1, usr0, usr1))

    # Vazamento de verdade cresce a CADA ciclo; a inicializacao unica da GUI nao. Repete criar/fechar (com os 4 icones) varias vezes.
    def cycle():
        a = T.TrayApp(watcher, lambda m: logs.append(m), hooks)
        t = threading.Thread(target=a.run, daemon=True); t.start()
        ok = a.ready.wait(15) and a.hwnd
        for stt in ("vr", "idle", "paused", "closed"): a._icon(stt)
        u32.PostMessageW(a.hwnd, T.WM_COMMAND, T.ID_QUIT, 0)
        t.join(8)
        return ok and not t.is_alive()
    cyc_ok = all(cycle() for _ in range(6))
    time.sleep(0.3)
    g2, usr2 = gdi_user_objects()
    print("  (apos mais 6 ciclos completos: GDI %d -> %d | USER %d -> %d)" % (g1, g2, usr1, usr2))
    check("6 ciclos abrir/fechar a bandeja terminam limpos", cyc_ok)
    check("sem vazamento de objetos GDI por ciclo (icones/bitmaps liberados)", g2 <= g1 + 1)
    check("sem vazamento de objetos USER por ciclo (janela/menus/icones liberados)", usr2 <= usr1 + 1)
    check("nenhum erro registrado pela bandeja", not [l for l in logs if "Erro" in l])
else:
    print("(parte B - Windows - pulada neste sistema)")

shutil.rmtree(tmp, ignore_errors=True)
ok = all(results) and results
print("\nRESULTADO:", "TUDO OK" if ok else "FALHOU")
sys.exit(0 if ok else 1)
