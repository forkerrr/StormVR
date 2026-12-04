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


def main():
    ap = argparse.ArgumentParser(description="Abre o SteamVR quando o celular StormVR comeca a transmitir.")
    ap.add_argument("--port", type=int, default=5556, help="porta UDP da pose (head_port do driver)")
    ap.add_argument("--min-packets", type=int, default=5, help="pacotes validos necessarios para considerar o celular conectado")
    ap.add_argument("--window", type=float, default=2.0, help="esses pacotes precisam chegar dentro de quantos segundos")
    ap.add_argument("--quiet-rearm", type=float, default=5.0, help="segundos de silencio do celular para rearmar depois que o SteamVR fecha")
    ap.add_argument("--proc", default="vrserver.exe", help="processo que indica SteamVR aberto")
    ap.add_argument("--poll", type=float, default=2.0, help="de quantos em quantos segundos checa se o SteamVR esta aberto (menor = mais CPU)")
    ap.add_argument("--launch-cmd", default="", help="(testes) comando no lugar de abrir o SteamVR pelo Steam")
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()
    log = Log(args.verbose)

    lock = single_instance()
    if lock is None:
        log("Ja existe um watcher rodando; saindo")
        return 0
    log("Watcher iniciado (porta UDP %d)" % args.port)

    probe = ProcessProbe(args.proc, max(0.2, args.poll))
    sock = None
    armed = True                 # False = acabou de fechar o SteamVR: espera o celular ficar quieto antes de reabrir
    steamvr_was_up = False
    recent = []                  # instantes dos ultimos pacotes validos (so enquanto armado; poda a cada pacote)
    last_packet = 0.0
    recv_timeout = min(1.0, max(0.2, args.poll))     # acorda no maximo ~1x/s quando nao chega nada

    try:
        while True:
            if probe.up():
                # SteamVR aberto: a porta e do driver. Solta e dorme (nenhum socket aberto, ~0% de CPU).
                if sock is not None:
                    sock.close(); sock = None
                if not steamvr_was_up:
                    log("SteamVR aberto: watcher solta a porta %d" % args.port)
                steamvr_was_up = True
                recent.clear()
                time.sleep(max(0.2, args.poll))
                continue
            if steamvr_was_up:
                steamvr_was_up = False
                armed = False                     # fechou: so rearma com o celular quieto
                log("SteamVR fechado: aguardando o celular ficar quieto por %.0fs para rearmar" % args.quiet_rearm)
                last_packet = time.monotonic()

            if sock is None:
                try:
                    sock = open_udp(args.port, recv_timeout)
                except OSError as e:
                    log("Nao consegui abrir a porta %d (%s); tentando de novo" % (args.port, e))
                    time.sleep(3.0)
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
                last_packet = now
                if not armed:
                    continue                      # caminho barato: celular ainda transmitindo apos fechar o SteamVR
                recent = [t for t in recent if now - t <= args.window]
                recent.append(now)
                if len(recent) >= args.min_packets:
                    log("Celular transmitindo (%s): abrindo o SteamVR" % addr[0])
                    sock.close(); sock = None     # solta a porta ANTES: o driver precisa dela assim que carregar
                    recent.clear()
                    if launch_steamvr(args, log):
                        # da tempo do vrserver aparecer (ate 90 s); se nao aparecer, volta a ouvir
                        t0 = time.monotonic()
                        while time.monotonic() - t0 < 90 and not probe.up(force=True):
                            time.sleep(1.0)
            elif not armed and now - last_packet >= args.quiet_rearm:
                armed = True
                log("Celular quieto: watcher armado de novo")
    except KeyboardInterrupt:
        pass
    finally:
        if sock is not None:
            sock.close()
        lock.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
