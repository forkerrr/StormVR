#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Teste do stormvr_watcher.py (Windows e Linux), sem SteamVR: usa um processo "falso" no lugar do vrserver e pacotes UDP simulados.
Uso:  python tests/test_watcher.py        (codigo de saida 0 = tudo certo)"""
import os, shutil, socket, subprocess, sys, tempfile, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
WATCHER = os.path.join(HERE, "..", "watcher", "stormvr_watcher.py")
IS_WIN = os.name == "nt"
PORT = 15556
PKT = b"STH1" + b"\0" * 56          # KbtHeadPacket valido: magic + 60 bytes
tmp = tempfile.mkdtemp(prefix="stormvr_wt_")
FAKE_NAME = "fakevr.exe" if IS_WIN else "fakevr"
FAKE = os.path.join(tmp, FAKE_NAME)
MARK = os.path.join(tmp, "launched")

if IS_WIN:      # processo "vrserver" falso: copia do ping.exe com outro nome (espera ~N-1 s)
    shutil.copy(os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "ping.exe"), FAKE)
    def fake_cmd(secs): return [FAKE, "-n", str(secs + 1), "127.0.0.1"]
else:
    os.symlink("/bin/sleep", FAKE)
    def fake_cmd(secs): return [FAKE, str(secs)]

# "abrir o SteamVR" de mentira: cria o marcador e sobe o processo falso por 7 s
HELPER = os.path.join(tmp, "fake_steamvr.py")
with open(HELPER, "w") as f:
    f.write("import subprocess, sys\nopen(%r, 'w').close()\nsubprocess.Popen(%r, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)\n"
            % (MARK, fake_cmd(7)))

def send(n, gap=0.02, junk=False, port=None):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    for _ in range(n):
        s.sendto(b"JUNK" + b"\0" * 10 if junk else PKT, ("127.0.0.1", port or PORT)); time.sleep(gap)
    s.close()

def fake_running():
    if IS_WIN:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq " + FAKE_NAME, "/NH"], capture_output=True, text=True).stdout
        return FAKE_NAME.lower() in out.lower()
    return subprocess.run(["pgrep", "-x", FAKE_NAME], capture_output=True).returncode == 0

def kill_fake():
    if IS_WIN: subprocess.run(["taskkill", "/F", "/IM", FAKE_NAME], capture_output=True)
    else: subprocess.run(["pkill", "-x", FAKE_NAME], capture_output=True)

def can_bind():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try: s.bind(("0.0.0.0", PORT)); return True
    except OSError: return False
    finally: s.close()

def wait_until(cond, timeout):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if cond(): return True
        time.sleep(0.2)
    return cond()

results = []
def check(name, cond):
    results.append(cond); print(("PASS  " if cond else "FAIL  ") + name, flush=True)

cmd = [sys.executable, WATCHER, "--port", str(PORT), "--proc", FAKE_NAME, "--quiet-rearm", "2", "--poll", "0.3",
       "--launch-cmd", '"%s" "%s"' % (sys.executable, HELPER), "--verbose"]
w = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
logs = []
threading.Thread(target=lambda: [logs.append(l.rstrip()) for l in w.stdout], daemon=True).start()
try:
    time.sleep(2.0)
    check("watcher segura a porta com o SteamVR fechado", not can_bind())
    send(30, junk=True); time.sleep(0.8)
    check("pacotes invalidos NAO abrem o SteamVR", not os.path.exists(MARK))
    send(3); time.sleep(3)
    check("so 3 pacotes validos NAO abrem o SteamVR", not os.path.exists(MARK))
    send(20)
    check("celular transmitindo ABRE o SteamVR", wait_until(lambda: os.path.exists(MARK) and fake_running(), 15))
    check("watcher SOLTA a porta para o driver quando o SteamVR esta aberto", wait_until(can_bind, 8))
    # o celular continua transmitindo enquanto o SteamVR roda e depois que ele fecha
    stop = [False]
    def keep():
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        while not stop[0]:
            try: s.sendto(PKT, ("127.0.0.1", PORT))
            except OSError: pass
            time.sleep(0.02)
    threading.Thread(target=keep, daemon=True).start()
    wait_until(lambda: not fake_running(), 30)
    os.remove(MARK); time.sleep(6)
    check("SteamVR fechou com o celular ainda transmitindo: NAO reabre sozinho", not os.path.exists(MARK) and not fake_running())
    stop[0] = True; time.sleep(4)             # celular quieto > 2 s -> rearma
    send(20)
    check("depois do celular ficar quieto e voltar: abre de novo", wait_until(lambda: os.path.exists(MARK), 15))
    # ---- monitor virtual: celular transmitindo mas SEM monitor -> espera (nao abre SteamVR vazio); quando o monitor aparece, abre
    w.terminate()
    for _ in range(20):                       # garante que nenhum "SteamVR" falso da fase anterior sobrou (senao o novo watcher nasce desarmado)
        kill_fake()
        if not fake_running(): break
        time.sleep(0.5)
    time.sleep(1)
    if os.path.exists(MARK): os.remove(MARK)
    sys.path.insert(0, os.path.join(HERE, "..", "watcher"))
    import stormvr_watcher as W
    logs2 = []
    a2 = W.parse_args(["--port", "15558", "--proc", FAKE_NAME, "--quiet-rearm", "2", "--poll", "0.3", "--launch-cmd", '"%s" "%s"' % (sys.executable, HELPER)])
    w2 = W.Watcher(a2, lambda m: logs2.append(m))
    monitor = [False]
    w2.ready_check = lambda: monitor[0]
    w2.start(); time.sleep(1.0)
    send(30, port=15558); time.sleep(0.5)
    check("celular transmitindo SEM monitor virtual: o watcher fica 'aguardando monitor' (a bandeja mostra o motivo)", w2.waiting == "monitor")
    time.sleep(2.0)
    check("e NAO abre o SteamVR vazio", not os.path.exists(MARK))
    time.sleep(2.0)
    check("se o celular para de transmitir, deixa de aguardar", w2.waiting is None)
    send(30, port=15558); time.sleep(0.3)
    monitor[0] = True
    t_end = time.time() + 12
    while time.time() < t_end and not os.path.exists(MARK):
        send(10, port=15558)
    check("quando o monitor virtual aparece (celular ainda transmitindo): abre o SteamVR", os.path.exists(MARK))
    check("e deixa de aguardar", w2.waiting is None)
    w2.stop(); kill_fake()
finally:
    w.terminate(); kill_fake(); shutil.rmtree(tmp, ignore_errors=True)
# ---- descoberta na rede: o app do celular pergunta "STORMVR?" por broadcast e o PC responde com nome e portas
import json as _json
sys.path.insert(0, os.path.join(HERE, "..", "watcher"))
import stormvr_watcher as _W
dlogs = []
disc = _W.DiscoveryResponder(lambda m: dlogs.append(m), port=15560, pose_port=5556, web_port=8787, name="PC-DE-TESTE")
disc.start(); time.sleep(0.5)
def ask(payload, wait=1.0):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.settimeout(wait)
    try:
        s.sendto(payload, ("127.0.0.1", 15560))
        return s.recvfrom(512)[0]
    except socket.timeout:
        return None
    finally:
        s.close()
r = ask(b"STORMVR?")
ok = bool(r) and r.startswith(b"STORMVR!")
info = _json.loads(r[8:]) if ok else {}
check("descoberta: 'STORMVR?' recebe 'STORMVR!' com nome e portas", ok and info == {"v": 1, "name": "PC-DE-TESTE", "pose": 5556, "web": 8787})
check("descoberta: pergunta desconhecida e ignorada (sem resposta)", ask(b"qualquer coisa", 0.6) is None)
got = sum(1 for _ in range(30) if ask(b"STORMVR?", 0.05))
check("descoberta: limita a 10 respostas por segundo (recebeu %d de 30 perguntas seguidas)" % got, 1 <= got <= 12)
disc.stop()
sock_free = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
try: sock_free.bind(("0.0.0.0", 15560)); freed = True
except OSError: freed = False
finally: sock_free.close()
check("descoberta: parar libera a porta e a thread termina", freed and not disc._thread.is_alive())

print("\n--- log do watcher ---"); print("\n".join(logs))
print("\nRESULTADO:", "TUDO OK" if all(results) and results else "FALHOU")
sys.exit(0 if all(results) and results else 1)
