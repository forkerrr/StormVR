#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
StormVR Watcher - abre o SteamVR SO quando o celular comeca a transmitir a pose.

Por que existe: o driver StormVR so cria o headset (tela cheia do VR) se o celular ja estiver transmitindo quando o
SteamVR inicia (hmd_need_phone). Este programinha fecha o ciclo: fica ouvindo a porta UDP da pose (5556) e, quando o
celular comeca a mandar, abre o SteamVR sozinho. Assim voce nao precisa abrir o SteamVR na mao, e quando um jogo
(ex.: Roblox) abre o SteamVR sem o celular, nada de VR aparece na sua tela.

Como funciona (leve: ~0% de CPU, so a biblioteca padrao do Python 3):
  - SteamVR FECHADO: escuta a UDP 5556. Chegaram alguns pacotes validos (magic "STH1", 60 bytes)? Solta a porta e abre o SteamVR.
  - SteamVR ABERTO (por qualquer motivo): SOLTA a porta para o driver poder usa-la, e so espera.
  - Se voce fechar o SteamVR com o celular ainda transmitindo, ele NAO reabre sozinho: so rearma depois que o celular
    ficar quieto alguns segundos (parar/iniciar o rastreamento no app).

Uso:  pyw -3 stormvr_watcher.py            (Windows, sem janela)     python stormvr_watcher.py --verbose   (para ver o log)
Log:  %LOCALAPPDATA%\\StormVR\\watcher.log
"""
import argparse
import os
import socket
import subprocess
import sys
import threading
import time

MAGIC = b"STH1"          # KBT_HEAD_MAGIC 0x31485453 em little endian
PACKET_SIZE = 60         # sizeof(KbtHeadPacket)
STEAMVR_APPID = "250820"
IS_WIN = os.name == "nt"


def log_path():
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    d = os.path.join(base, "StormVR") if IS_WIN else base
    try:
        os.makedirs(d, exist_ok=True)
    except OSError:
        pass
    return os.path.join(d, "watcher.log")


class Log:
    def __init__(self, verbose):
        self.verbose = verbose
        self.path = log_path()

    def __call__(self, msg):
        line = time.strftime("%H:%M:%S ") + msg
        if self.verbose:
            print(line, flush=True)
        try:
            if os.path.exists(self.path) and os.path.getsize(self.path) > 200_000:   # nao deixa o log crescer sem fim
                os.replace(self.path, self.path + ".old")
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(time.strftime("%Y-%m-%d ") + line + "\n")
        except OSError:
            pass


def _make_win_scanner():
    """Varredura de processos DENTRO deste processo (API do Windows): ~1 ms, sem criar processo novo (o tasklist custa 30-100 ms)."""
    import ctypes
    from ctypes import wintypes as wt
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)

    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD),
                    ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wt.DWORD), ("cntThreads", wt.DWORD),
                    ("th32ParentProcessID", wt.DWORD), ("pcPriClassBase", wt.LONG), ("dwFlags", wt.DWORD),
                    ("szExeFile", ctypes.c_wchar * 260)]

    k32.CreateToolhelp32Snapshot.argtypes = [wt.DWORD, wt.DWORD]
    k32.CreateToolhelp32Snapshot.restype = wt.HANDLE
    k32.Process32FirstW.argtypes = [wt.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
    k32.Process32FirstW.restype = wt.BOOL
    k32.Process32NextW.argtypes = [wt.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
    k32.Process32NextW.restype = wt.BOOL
    k32.CloseHandle.argtypes = [wt.HANDLE]
    invalid = ctypes.c_void_p(-1).value

    def scan(name_lower):
        snap = k32.CreateToolhelp32Snapshot(0x2, 0)          # TH32CS_SNAPPROCESS
        if snap is None or snap == invalid:
            return None
        try:
            pe = PROCESSENTRY32W()
            pe.dwSize = ctypes.sizeof(pe)
            if not k32.Process32FirstW(snap, ctypes.byref(pe)):
                return None                                  # nunca acontece num Windows saudavel -> usa o plano B
            while True:
                if pe.szExeFile.lower() == name_lower:
                    return True
                if not k32.Process32NextW(snap, ctypes.byref(pe)):
                    return False
        finally:
            k32.CloseHandle(snap)                            # sempre fecha o handle (sem vazamento)
    return scan


def _tasklist_running(name):
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq " + name, "/NH"], capture_output=True, text=True,
                         creationflags=0x08000000, timeout=10).stdout     # CREATE_NO_WINDOW
    return name.lower() in out.lower()


class ProcessProbe:
    """Diz se um processo esta rodando, com cache: no maximo uma varredura a cada 'interval' segundos."""

    def __init__(self, name, interval):
        self.name, self.interval = name, interval
        self._at, self._val = -1e9, False
        self._scan = None
        if IS_WIN:
            try:
                self._scan = _make_win_scanner()
            except Exception:
                self._scan = None                            # sem ctypes: cai no tasklist

    def up(self, force=False):
        now = time.monotonic()
        if not force and now - self._at < self.interval:
            return self._val
        self._at = now
        try:
            if IS_WIN:
                r = None
                if self._scan is not None:
                    try:
                        r = self._scan(self.name.lower())
                    except Exception:
                        r = None
                self._val = _tasklist_running(self.name) if r is None else r
            else:
                self._val = subprocess.run(["pgrep", "-x", self.name], capture_output=True, timeout=10).returncode == 0
        except (OSError, subprocess.SubprocessError):
            pass                                             # mantem o ultimo valor conhecido
        return self._val


DISCOVERY_PORT = 5559
DISCOVERY_QUERY = b"STORMVR?"
DISCOVERY_REPLY = b"STORMVR!"


class DiscoveryResponder:
    """Responde 'quem e StormVR?' na rede local: o app do celular manda um broadcast UDP e acha o PC sozinho (nada de digitar IP).
    Pergunta:  STORMVR?      Resposta (unicast para quem perguntou):  STORMVR!{"v":1,"name":"<PC>","pose":5556,"web":8787}
    Uma thread dormindo em recvfrom (acorda 1x/s para poder parar); responde no maximo 10 vezes por segundo (ignora o resto)."""

    def __init__(self, log, port=DISCOVERY_PORT, pose_port=5556, web_port=8787, name=None):
        self.log, self.port, self.pose_port, self.web_port = log, port, pose_port, web_port
        self.name = name or socket.gethostname()
        self.stop_evt = threading.Event()
        self._thread = None
        self.answered = 0

    def reply_for(self, data):
        if data.strip() != DISCOVERY_QUERY:
            return None
        import json
        body = json.dumps({"v": 1, "name": self.name, "pose": self.pose_port, "web": self.web_port}, ensure_ascii=True, separators=(",", ":"))
        return DISCOVERY_REPLY + body.encode("ascii")

    def start(self):
        self._thread = threading.Thread(target=self._run, name="stormvr-discovery", daemon=True)
        self._thread.start()

    def stop(self, timeout=3.0):
        self.stop_evt.set()
        if self._thread is not None:
            self._thread.join(timeout)

    def _run(self):
        sock = None
        window_start, count = time.monotonic(), 0
        try:
            while not self.stop_evt.is_set():
                if sock is None:
                    try:
                        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                        sock.bind(("0.0.0.0", self.port))
                        sock.settimeout(1.0)
                    except OSError as e:
                        if sock is not None:
                            sock.close(); sock = None
                        self.log("Descoberta: nao consegui abrir a porta %d (%s); tentando de novo em 10 s" % (self.port, e))
                        self.stop_evt.wait(10.0)
                        continue
                try:
                    data, addr = sock.recvfrom(256)
                except socket.timeout:
                    continue
                except OSError:
                    sock.close(); sock = None
                    continue
                now = time.monotonic()
                if now - window_start >= 1.0:
                    window_start, count = now, 0
                reply = self.reply_for(data)
                if reply is None or count >= 10:
                    continue
                count += 1
                try:
                    sock.sendto(reply, addr)
                    self.answered += 1
                except OSError:
                    pass
        finally:
            if sock is not None:
                sock.close()


def has_virtual_monitor():
    """True se existe algum monitor na area de trabalho alem do principal (o monitor virtual do Apollo, ou um segundo monitor).
    Fora do Windows devolve True. Mesma regra do driver: o headset nunca e criado sobre o monitor principal sem autorizacao."""
    if not IS_WIN:
        return True
    import ctypes
    from ctypes import wintypes as wt

    class DISPLAY_DEVICEW(ctypes.Structure):
        _fields_ = [("cb", wt.DWORD), ("DeviceName", wt.WCHAR * 32), ("DeviceString", wt.WCHAR * 128), ("StateFlags", wt.DWORD),
                    ("DeviceID", wt.WCHAR * 128), ("DeviceKey", wt.WCHAR * 128)]

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.EnumDisplayDevicesW.argtypes = [wt.LPCWSTR, wt.DWORD, ctypes.POINTER(DISPLAY_DEVICEW), wt.DWORD]
    user32.EnumDisplayDevicesW.restype = wt.BOOL
    attached, primary_flag, mirroring = 0x1, 0x4, 0x8
    for i in range(64):
        dd = DISPLAY_DEVICEW()
        dd.cb = ctypes.sizeof(dd)
        if not user32.EnumDisplayDevicesW(None, i, ctypes.byref(dd), 0):
            break
        if (dd.StateFlags & attached) and not (dd.StateFlags & mirroring) and not (dd.StateFlags & primary_flag):
            return True
    return False


def launch_steamvr(args, log):
    try:
        if args.launch_cmd:
            subprocess.Popen(args.launch_cmd, shell=True)
        elif IS_WIN:
            os.startfile("steam://rungameid/" + STEAMVR_APPID)       # mesmo caminho que o app de config usa para reiniciar o SteamVR
        else:
            log("Sem --launch-cmd fora do Windows: nada a abrir")
            return False
        return True
    except OSError as e:
        log("Falha ao abrir o SteamVR: %s" % e)
        return False


def single_instance():
    """Evita duas copias: segura uma porta local (o Windows libera quando o processo morre)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("127.0.0.1", 55876))
        s.listen(1)
        return s
    except OSError:
        return None


def open_udp(port, timeout):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("0.0.0.0", port))
    s.settimeout(timeout)
    return s


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description="Abre o SteamVR quando o celular StormVR comeca a transmitir.")
    ap.add_argument("--port", type=int, default=5556, help="porta UDP da pose (head_port do driver)")
    ap.add_argument("--min-packets", type=int, default=5, help="pacotes validos necessarios para considerar o celular conectado")
    ap.add_argument("--window", type=float, default=2.0, help="esses pacotes precisam chegar dentro de quantos segundos")
    ap.add_argument("--quiet-rearm", type=float, default=5.0, help="segundos de silencio do celular para rearmar depois que o SteamVR fecha")
    ap.add_argument("--proc", default="vrserver.exe", help="processo que indica SteamVR aberto")
    ap.add_argument("--poll", type=float, default=2.0, help="de quantos em quantos segundos checa se o SteamVR esta aberto (menor = mais CPU)")
    ap.add_argument("--launch-cmd", default="", help="(testes) comando no lugar de abrir o SteamVR pelo Steam")
    ap.add_argument("--verbose", action="store_true")
    return ap.parse_args(argv)


class Watcher:
    """Motor do watcher. Pode rodar na thread principal (linha de comando) ou numa thread (bandeja)."""

    def __init__(self, args, log, on_launch=None):
        self.args, self.log, self.on_launch = args, log, on_launch
        self.probe = ProcessProbe(args.proc, max(0.2, args.poll))
        self.stop_evt = threading.Event()
        self.paused = False          # bandeja: "abrir o SteamVR sozinho" desligado -> nao escuta e nao abre nada
        self.steamvr_up = False      # visto no ultimo ciclo
        self.armed = True            # False = acabou de fechar o SteamVR: espera o celular ficar quieto antes de reabrir
        self.phone_at = 0.0          # instante (monotonic) do ultimo pacote valido; so atualiza enquanto o watcher escuta
        self.ready_check = None      # bandeja: callable() -> True quando ha monitor para o headset (monitor virtual ou uso do principal autorizado)
        self.waiting = None          # 'monitor' enquanto o celular transmite mas ainda nao ha monitor virtual
        self._ready_at, self._ready_val = -1e9, True
        self._thread = None

    # --- usado pela bandeja
    def phone_recent(self, within=3.0):
        return self.phone_at > 0 and time.monotonic() - self.phone_at < within

    def _ready(self):
        """ready_check com cache de 1,5 s (enumerar monitores a cada pacote seria desperdicio)."""
        if self.ready_check is None:
            return True
        now = time.monotonic()
        if now - self._ready_at >= 1.5:
            self._ready_at = now
            try:
                self._ready_val = bool(self.ready_check())
            except Exception:
                self._ready_val = True           # na duvida nao trava o usuario
        return self._ready_val

    def launch_now(self):
        ok = launch_steamvr(self.args, self.log)
        if ok:
            self.log("SteamVR aberto manualmente (bandeja)")
        return ok

    def start(self):
        self._thread = threading.Thread(target=self.run, name="stormvr-watcher", daemon=True)
        self._thread.start()

    def stop(self, timeout=4.0):
        self.stop_evt.set()
        if self._thread is not None:
            self._thread.join(timeout)

    # --- loop principal
    def run(self):
        args, log, probe = self.args, self.log, self.probe
        sock = None
        recent = []                  # instantes dos ultimos pacotes validos (so enquanto armado; poda a cada pacote)
        last_packet = 0.0
        poll = max(0.2, args.poll)
        recv_timeout = min(1.0, poll)     # acorda no maximo ~1x/s quando nao chega nada
        try:
            while not self.stop_evt.is_set():
                up = probe.up()
                if up:
                    # SteamVR aberto: a porta e do driver. Solta e dorme (nenhum socket aberto, ~0% de CPU).
                    if sock is not None:
                        sock.close(); sock = None
                    if not self.steamvr_up:
                        log("SteamVR aberto: watcher solta a porta %d" % args.port)
                    self.steamvr_up = True
                    recent.clear()
                    self.stop_evt.wait(poll)
                    continue
                if self.steamvr_up:
                    self.steamvr_up = False
                    self.armed = False                # fechou: so rearma com o celular quieto
                    log("SteamVR fechado: aguardando o celular ficar quieto por %.0fs para rearmar" % args.quiet_rearm)
                    last_packet = time.monotonic()

                if self.paused:                       # nao escuta nem segura a porta enquanto pausado
                    if sock is not None:
                        sock.close(); sock = None
                    recent.clear()
                    self.stop_evt.wait(poll)
                    continue

                if sock is None:
                    try:
                        sock = open_udp(args.port, recv_timeout)
                    except OSError as e:
                        log("Nao consegui abrir a porta %d (%s); tentando de novo" % (args.port, e))
                        self.stop_evt.wait(3.0)
                        continue
                try:
                    data, addr = sock.recvfrom(256)
                except socket.timeout:
                    data = None
                except OSError:
                    sock.close(); sock = None
                    continue

                now = time.monotonic()
                if data is not None:
                    if len(data) != PACKET_SIZE or data[:4] != MAGIC:
                        continue                      # lixo de outro programa na porta
                    last_packet = self.phone_at = now
                    if not self.armed:
                        continue                      # caminho barato: celular ainda transmitindo apos fechar o SteamVR
                    recent = [t for t in recent if now - t <= args.window]
                    recent.append(now)
                    if len(recent) >= args.min_packets:
                        if not self._ready():     # sem monitor virtual o headset nao seria criado: espera em vez de abrir um SteamVR vazio
                            if self.waiting is None:
                                self.waiting = "monitor"
                                log("Celular transmitindo, mas nao ha monitor virtual: aguardando (inicie o stream do Apollo)")
                            continue
                        self.waiting = None
                        log("Celular transmitindo (%s): abrindo o SteamVR" % addr[0])
                        sock.close(); sock = None     # solta a porta ANTES: o driver precisa dela assim que carregar
                        recent.clear()
                        if launch_steamvr(args, log):
                            if self.on_launch:
                                try: self.on_launch(addr[0])
                                except Exception: pass
                            # da tempo do vrserver aparecer (ate 90 s); se nao aparecer, volta a ouvir
                            t0 = time.monotonic()
                            while time.monotonic() - t0 < 90 and not probe.up(force=True) and not self.stop_evt.is_set():
                                self.stop_evt.wait(1.0)
                else:
                    if self.waiting and now - last_packet >= 3.0:
                        self.waiting = None       # o celular parou: nao ha mais o que esperar
                    if not self.armed and now - last_packet >= args.quiet_rearm:
                        self.armed = True
                        log("Celular quieto: watcher armado de novo")
        finally:
            if sock is not None:
                sock.close()


def main():
    args = parse_args()
    log = Log(args.verbose)
    lock = single_instance()
    if lock is None:
        log("Ja existe um watcher rodando; saindo")
        return 0
    log("Watcher iniciado (porta UDP %d)" % args.port)
    try:
        Watcher(args, log).run()
    except KeyboardInterrupt:
        pass
    finally:
        lock.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
