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

# ------------------------------------------------------------------ A5: monitor principal (hmd_allow_primary) e preferencias da bandeja
check("hmd_allow_primary comeca desligado (nao cobrir a tela do usuario)", T.read_allow_primary(vs) is False)
T.write_bool(vs, "hmd_allow_primary", True)
check("grava hmd_allow_primary=true sem perder as outras chaves", T.read_allow_primary(vs) is True and json.load(open(vs, encoding="utf-8"))["driver_stormvr"]["fov"] == 90.5)
pf = os.path.join(tmp, "sub", "tray.json")
check("preferencias: padrao = fechar o SteamVR sem uso", T.load_prefs(pf) == {"auto_close": True})
check("preferencias: salva (criando a pasta) e le de volta", T.save_prefs(pf, {"auto_close": False}) and T.load_prefs(pf) == {"auto_close": False})
with open(pf, "w") as f: f.write("lixo")
check("preferencias corrompidas: volta ao padrao sem erro", T.load_prefs(pf) == {"auto_close": True})

# ------------------------------------------------------------------ A6: textos para "sem monitor virtual"
check("aberto sem headset por falta de monitor virtual: explica o motivo", T.describe(True, {"mode": "idle", "reason": "monitor"}, False, False)[1].startswith("Sem monitor virtual"))
check("aberto sem headset por falta de celular: motivo diferente", T.describe(True, {"mode": "idle", "reason": "phone"}, False, False)[1] == "Celular: nao conectado")
check("watcher esperando monitor virtual (SteamVR fechado)", "monitor virtual" in T.describe(False, {}, True, False, "monitor")[1])

# ------------------------------------------------------------------ A7: fechar sozinho o SteamVR que ninguem usa (Discord / consumo)
IC = T.IdleCloser
c = IC()
check("ocioso por menos de 15 s: nao fecha", not c.update(0, True, "idle", "0", False, True) and not c.update(14, True, "idle", "0", False, True))
check("ocioso por 15 s sem nenhum compositor: FECHA", c.update(15, True, "idle", "0", False, True) is True)
check("logo depois nao repete (intervalo de 60 s)", not c.update(16, True, "idle", "0", False, True) and not c.update(40, True, "idle", "0", False, True))
c = IC()
c.update(0, True, "idle", "0", True, True)
check("headset de OUTRA marca em uso (vrcompositor rodando): NUNCA fecha", not c.update(500, True, "idle", "0", True, True))
c = IC(); c.update(0, True, "idle", "0", False, True)
check("compositor aparece no meio da espera: zera a contagem", not c.update(10, True, "idle", "0", True, True) and not c.update(20, True, "idle", "0", False, True))
c = IC(); c.update(0, True, "idle", "0", False, False)
check("opcao desligada no menu: nunca fecha", not c.update(999, True, "idle", "0", False, False))
c = IC(); c.update(0, True, "vr", "1", False, True)
check("VR ativo com celular transmitindo: nunca fecha", not c.update(9999, True, "vr", "1", False, True))
c = IC(); c.update(0, True, "vr", "2", False, True)
check("celular sem sinal por menos de 2 min: espera", not c.update(100, True, "vr", "2", False, True))
check("celular sem sinal por 2 min: fecha", c.update(120, True, "vr", "2", False, True) is True)
c = IC(); c.update(0, True, "vr", "2", False, True); c.update(60, True, "vr", "1", False, True)
check("celular voltou antes: zera a contagem", not c.update(130, True, "vr", "2", False, True))
c = IC(); c.update(0, True, None, None, False, True)
check("SteamVR aberto mas o driver nao escreveu status (outro headset/driver): nao mexe", not c.update(9999, True, None, None, False, True))
c = IC(); c.update(0, True, "idle", "0", False, True)
check("SteamVR fechou por conta propria: zera", not c.update(10, False, None, None, False, True) and not c.update(20, True, "idle", "0", False, True))

# menu: novas opcoes
m = model(auto_close=False, allow_primary=True)
check("menu: 'fechar sozinho' reflete a preferencia", item(m, T.ID_AUTOCLOSE)["checked"] is False)
check("menu: 'usar monitor principal' habilitado e marcado com o SteamVR fechado", item(m, T.ID_ALLOWPRIMARY)["enabled"] and item(m, T.ID_ALLOWPRIMARY)["checked"])
check("menu: 'usar monitor principal' desabilitado com o SteamVR aberto", not item(model(steamvr_up=True, mode="idle"), T.ID_ALLOWPRIMARY)["enabled"])
ids = [x["id"] for x in m if x["kind"] == "item" and x["id"]]
check("menu: ids continuam unicos", len(ids) == len(set(ids)))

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
    prefs_b = os.path.join(tmp, "prefs_b", "tray.json")
    hooks = {"settings_path": lambda: vs, "status_path": lambda: status_path, "autostart_get": lambda: False,
             "prefs_path": lambda: prefs_b, "compositor_up": lambda: False,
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
    before = T.read_allow_primary(vs)
    post(T.ID_ALLOWPRIMARY); check("comando 'usar monitor principal' inverte hmd_allow_primary no arquivo", wait_for(lambda: T.read_allow_primary(vs) is (not before)))
    post(T.ID_AUTOCLOSE); check("comando 'fechar sozinho' desliga e grava a preferencia", wait_for(lambda: app.prefs.get("auto_close") is False and T.load_prefs(prefs_b)["auto_close"] is False))
    post(T.ID_AUTOCLOSE); check("e liga de novo", wait_for(lambda: app.prefs.get("auto_close") is True))
    import stormvr_watcher as _W
    check("has_virtual_monitor() roda no Windows e devolve um booleano", isinstance(_W.has_virtual_monitor(), bool))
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
