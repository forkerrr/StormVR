// Teste do driver StormVR SEM precisar do SteamVR nem de headset.
// Carrega a driver_stormvr.dll de verdade, entrega um "SteamVR de mentira" (interfaces simuladas) e confere a regra hmd_need_phone:
//   cenario 1: sem celular       -> NAO cria headset, solta a porta UDP, nao deixa thread/timer ligados, CPU ~0
//   cenario 2: celular transmite -> headset e o PRIMEIRO dispositivo (indice 0), controles vem depois
//   cenario 3: hmd_need_phone=0  -> comportamento antigo (headset mesmo sem celular)
//   cenario 4: hmd_enabled=0     -> sem headset (como sempre)
// Uso:  driver_gate_test.exe <1|2|3|4> [caminho\driver_stormvr.dll]      (cada cenario roda em um processo separado)
#define WIN32_LEAN_AND_MEAN
#include <winsock2.h>
#include <windows.h>
#include <tlhelp32.h>
#include <atomic>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <mutex>
#include <string>
#include <thread>
#include <vector>
#include "openvr_driver.h"
#include "protocol.h"

using namespace vr;

// ---------------------------------------------------------------- SteamVR de mentira
struct MockSettings : IVRSettings {
    std::map<std::string, bool> b; std::map<std::string, int> i;
    const char* GetSettingsErrorNameFromEnum(EVRSettingsError) override { return "mock"; }
    void SetBool(const char*, const char* k, bool v, EVRSettingsError* e) override { b[k] = v; if (e) *e = VRSettingsError_None; }
    void SetInt32(const char*, const char* k, int32_t v, EVRSettingsError* e) override { i[k] = v; if (e) *e = VRSettingsError_None; }
    void SetFloat(const char*, const char*, float, EVRSettingsError* e) override { if (e) *e = VRSettingsError_None; }
    void SetString(const char*, const char*, const char*, EVRSettingsError* e) override { if (e) *e = VRSettingsError_None; }
    bool GetBool(const char*, const char* k, EVRSettingsError* e) override {
        auto it = b.find(k); if (it == b.end()) { if (e) *e = VRSettingsError_UnsetSettingHasNoDefault; return false; }
        if (e) *e = VRSettingsError_None; return it->second; }
    int32_t GetInt32(const char*, const char* k, EVRSettingsError* e) override {
        auto it = i.find(k); if (it == i.end()) { if (e) *e = VRSettingsError_UnsetSettingHasNoDefault; return 0; }
        if (e) *e = VRSettingsError_None; return it->second; }
    float GetFloat(const char*, const char*, EVRSettingsError* e) override { if (e) *e = VRSettingsError_UnsetSettingHasNoDefault; return 0; }
    void GetString(const char*, const char*, char* v, uint32_t n, EVRSettingsError* e) override { if (n) v[0] = 0; if (e) *e = VRSettingsError_UnsetSettingHasNoDefault; }
    void RemoveSection(const char*, EVRSettingsError* e) override { if (e) *e = VRSettingsError_None; }
    void RemoveKeyInSection(const char*, const char*, EVRSettingsError* e) override { if (e) *e = VRSettingsError_None; }
};
struct MockHost : IVRServerDriverHost {
    std::vector<int> classes; std::vector<std::string> serials;
    bool TrackedDeviceAdded(const char* s, ETrackedDeviceClass c, ITrackedDeviceServerDriver*) override { classes.push_back((int)c); serials.push_back(s); return true; }
    void TrackedDevicePoseUpdated(uint32_t, const DriverPose_t&, uint32_t) override {}
    void VsyncEvent(double) override {}
    void VendorSpecificEvent(uint32_t, EVREventType, const VREvent_Data_t&, double) override {}
    bool IsExiting() override { return false; }
    bool PollNextEvent(VREvent_t*, uint32_t) override { return false; }
    void GetRawTrackedDevicePoses(float, TrackedDevicePose_t*, uint32_t) override {}
    void RequestRestart(const char*, const char*, const char*, const char*) override {}
    uint32_t GetFrameTimings(Compositor_FrameTiming*, uint32_t) override { return 0; }
    void SetDisplayEyeToHead(uint32_t, const HmdMatrix34_t&, const HmdMatrix34_t&) override {}
    void SetDisplayProjectionRaw(uint32_t, const HmdRect2_t&, const HmdRect2_t&) override {}
    void SetRecommendedRenderTargetSize(uint32_t, uint32_t, uint32_t) override {}
};
struct MockLog : IVRDriverLog {
    std::mutex m; std::vector<std::string> lines;
    void Log(const char* s) override { std::lock_guard<std::mutex> lk(m); std::string t(s); while (!t.empty() && (t.back() == '\n')) t.pop_back(); lines.push_back(t); }
};
struct MockContext : IVRDriverContext {
    MockSettings st; MockHost host; MockLog log; char dummy[256] = {};   // Properties/DriverManager/Resources: o Init so checa que existem
    void* GetGenericInterface(const char* n, EVRInitError* e) override {
        if (e) *e = VRInitError_None;
        if (!strcmp(n, IVRSettings_Version)) return &st;
        if (!strcmp(n, IVRServerDriverHost_Version)) return &host;
        if (!strcmp(n, IVRDriverLog_Version)) return &log;
        if (!strcmp(n, IVRProperties_Version) || !strcmp(n, IVRDriverManager_Version) || !strcmp(n, IVRResources_Version)) return dummy;
        if (e) *e = VRInitError_Init_InterfaceNotFound;
        return nullptr;
    }
    DriverHandle_t GetDriverHandle() override { return 1; }
};

// ---------------------------------------------------------------- utilidades
static bool CanBindUdp(int port) {
    SOCKET s = socket(AF_INET, SOCK_DGRAM, 0);
    sockaddr_in a = {}; a.sin_family = AF_INET; a.sin_port = htons((u_short)port); a.sin_addr.s_addr = htonl(INADDR_ANY);
    const bool ok = bind(s, (sockaddr*)&a, sizeof(a)) == 0;
    closesocket(s); return ok;
}
static int ThreadCount() {
    int n = 0; const DWORD me = GetCurrentProcessId();
    HANDLE s = CreateToolhelp32Snapshot(TH32CS_SNAPTHREAD, 0);
    if (s == INVALID_HANDLE_VALUE) return -1;
    THREADENTRY32 t = {}; t.dwSize = sizeof(t);
    for (BOOL ok = Thread32First(s, &t); ok; ok = Thread32Next(s, &t)) if (t.th32OwnerProcessID == me) ++n;
    CloseHandle(s); return n;
}
static double CpuSeconds() {
    FILETIME c, e, k, u; GetProcessTimes(GetCurrentProcess(), &c, &e, &k, &u);
    auto v = [](FILETIME f) { return (double)(((ULONGLONG)f.dwHighDateTime << 32) | f.dwLowDateTime) / 1e7; };
    return v(k) + v(u);
}
static ULONG TimerResolution100ns() {      // resolucao atual do timer do Windows (156250 = 15,6 ms; 10000 = 1 ms)
    typedef LONG(NTAPI * Fn)(PULONG, PULONG, PULONG);
    Fn f = (Fn)GetProcAddress(GetModuleHandleA("ntdll.dll"), "NtQueryTimerResolution");
    ULONG mn = 0, mx = 0, cur = 0; if (f) f(&mn, &mx, &cur); return cur;
}
// "celular": manda a pose por UDP a ~200 Hz
struct FakePhone {
    std::atomic<bool> run{ true }; std::thread th;
    void Start() {
        th = std::thread([this] {
            SOCKET s = socket(AF_INET, SOCK_DGRAM, 0);
            sockaddr_in a = {}; a.sin_family = AF_INET; a.sin_port = htons(KBT_PORT_HEAD); a.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
            KbtHeadPacket p = {}; p.magic = KBT_HEAD_MAGIC; p.deviceId = 7; p.session = 12345; p.quat[0] = 1.f;
            while (run) {
                ++p.seq; p.timeUs = (uint64_t)std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now().time_since_epoch()).count();
                sendto(s, (const char*)&p, sizeof(p), 0, (sockaddr*)&a, sizeof(a));
                std::this_thread::sleep_for(std::chrono::milliseconds(5));
            }
            closesocket(s);
        });
    }
    void Stop() { run = false; if (th.joinable()) th.join(); }
};

// status.ini do driver (para a bandeja): le o arquivo em %LOCALAPPDATA%\StormVR\status.ini  (o teste aponta LOCALAPPDATA para uma pasta temporaria)
static std::map<std::string, std::string> ReadStatus() {
    std::map<std::string, std::string> m;
    char base[MAX_PATH] = {}; GetEnvironmentVariableA("LOCALAPPDATA", base, MAX_PATH);
    FILE* f = nullptr; fopen_s(&f, (std::string(base) + "\\StormVR\\status.ini").c_str(), "rb");
    if (!f) return m;
    char line[200];
    while (fgets(line, sizeof(line), f)) {
        std::string t(line); while (!t.empty() && (t.back() == '\n' || t.back() == '\r')) t.pop_back();
        const size_t e = t.find('='); if (e != std::string::npos) m[t.substr(0, e)] = t.substr(e + 1);
    }
    fclose(f); return m;
}
static bool WaitStatus(const char* key, const char* want, int ms) {
    for (int t = 0; t <= ms; t += 50) { auto m = ReadStatus(); if (m.count(key) && m[key] == want) return true; Sleep(50); }
    return false;
}

static int AttachedMonitors() {     // quantos monitores estao na area de trabalho (mesma ideia do driver)
    int n = 0; DISPLAY_DEVICEA dd = {}; dd.cb = sizeof(dd);
    for (DWORD i = 0; EnumDisplayDevicesA(nullptr, i, &dd, 0); ++i)
        if ((dd.StateFlags & DISPLAY_DEVICE_ATTACHED_TO_DESKTOP) && !(dd.StateFlags & DISPLAY_DEVICE_MIRRORING_DRIVER)) ++n;
    return n;
}

static int g_fail = 0;
static void Check(const char* name, bool ok) { std::printf("  %s  %s\n", ok ? "PASS" : "FAIL", name); if (!ok) ++g_fail; std::fflush(stdout); }
static bool HasHmd(const std::vector<int>& c) { for (int x : c) if (x == TrackedDeviceClass_HMD) return true; return false; }
static int CountClass(const std::vector<int>& c, int k) { int n = 0; for (int x : c) if (x == k) ++n; return n; }

int main(int argc, char** argv) {
    const int sc = argc > 1 ? std::atoi(argv[1]) : 0;
    const char* dll = argc > 2 ? argv[2] : "driver_stormvr.dll";
    WSADATA w; WSAStartup(MAKEWORD(2, 2), &w);
    {   // pasta temporaria como LOCALAPPDATA: o driver grava status.ini aqui e nao mexe nos arquivos reais do usuario
        char tmp[MAX_PATH] = {}; GetTempPathA(MAX_PATH, tmp);
        const std::string d = std::string(tmp) + "stormvr_gate_" + std::to_string(GetCurrentProcessId());
        CreateDirectoryA(d.c_str(), nullptr); SetEnvironmentVariableA("LOCALAPPDATA", d.c_str());
    }

    HMODULE h = LoadLibraryA(dll);
    if (!h) { std::printf("  FAIL  nao consegui carregar %s (erro %lu)\n", dll, GetLastError()); return 2; }
    typedef void* (*Factory)(const char*, int*);
    Factory f = (Factory)GetProcAddress(h, "HmdDriverFactory");
    Check("DLL exporta HmdDriverFactory", f != nullptr); if (!f) return 2;
    int rc = 0;
    auto* prov = (IServerTrackedDeviceProvider*)f(IServerTrackedDeviceProvider_Version, &rc);
    Check("fabrica devolve o provider", prov != nullptr); if (!prov) return 2;

    MockContext ctx;
    ctx.st.b["config_overlay"] = false; ctx.st.b["web_autostart"] = false;      // nao abrir app de config / painel web no teste
    ctx.st.b["hmd_primary_monitor"] = false; ctx.st.b["hmd_force_fs"] = false;    // nao mexer nos monitores da maquina de teste
    if (sc != 5) ctx.st.b["hmd_allow_primary"] = true;     // o servidor de teste so tem o monitor principal: autoriza usa-lo (cenario 5 testa a recusa)
    if (sc == 3) ctx.st.b["hmd_need_phone"] = false;
    if (sc == 4) ctx.st.b["hmd_enabled"] = false;

    FakePhone phone;
    if (sc == 2 || sc == 5) { phone.Start(); std::this_thread::sleep_for(std::chrono::milliseconds(300)); }

    const int threadsBefore = ThreadCount();
    const ULONG timerBefore = TimerResolution100ns();
    const auto t0 = std::chrono::steady_clock::now();
    EVRInitError err = prov->Init(&ctx);
    const double initSec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::printf("  (Init levou %.2f s; dispositivos criados: %zu)\n", initSec, ctx.host.classes.size());
    for (auto& l : ctx.log.lines) std::printf("  [log] %s\n", l.c_str());
    Check("Init devolve VRInitError_None", err == VRInitError_None);

    const int hmds = CountClass(ctx.host.classes, TrackedDeviceClass_HMD);
    const int pads = CountClass(ctx.host.classes, TrackedDeviceClass_Controller);

    if (sc == 1) {
        Check("SEM celular: headset NAO e criado", hmds == 0);
        Check("SEM celular: os 2 controles continuam existindo", pads == 2);
        Check("SEM celular: a porta UDP da pose foi SOLTA (outro usuario/sessao pode usar)", CanBindUdp(KBT_PORT_HEAD));
        Check("SEM celular: portas dos controles (UDP) livres", CanBindUdp(KBT_PORT_PC) && CanBindUdp(KBT_PORT_PC_LEFT));
        { auto st = ReadStatus(); Check("SEM celular: status.ini diz mode=idle e phone=0 (para a bandeja)", st["mode"] == "idle" && st["phone"] == "0"); }
        Check("SEM celular: nenhuma thread ficou rodando", ThreadCount() <= threadsBefore);
        Check("SEM celular: timer de 1 ms do Windows NAO foi ligado", TimerResolution100ns() >= timerBefore);
        const double c0 = CpuSeconds(); std::this_thread::sleep_for(std::chrono::seconds(3)); const double used = CpuSeconds() - c0;
        std::printf("  (CPU gasta em 3 s ociosos: %.3f s)\n", used);
        Check("SEM celular: consumo de CPU ocioso ~zero (< 0,05 s em 3 s)", used < 0.05);
    } else if (sc == 2) {
        Check("COM celular: headset e criado", hmds == 1);
        Check("COM celular: headset e o PRIMEIRO dispositivo (indice 0)", !ctx.host.classes.empty() && ctx.host.classes[0] == TrackedDeviceClass_HMD);
        Check("COM celular: os 2 controles tambem", pads == 2);
        Check("COM celular: Init nao esperou a toa (< 2 s)", initSec < 2.0);
        Check("COM celular: status.ini diz mode=vr", WaitStatus("mode", "vr", 1000));
        Check("COM celular: status.ini passa a phone=1 (transmitindo)", WaitStatus("phone", "1", 4000));
        std::printf("  (resolucao do timer: antes %lu -> depois %lu, em unidades de 100 ns)\n", timerBefore, TimerResolution100ns());
    } else if (sc == 3) {
        Check("hmd_need_phone=false: headset criado mesmo sem celular (comportamento antigo)", hmds == 1);
    } else if (sc == 5) {
        const int mons = AttachedMonitors();
        std::printf("  (monitores na area de trabalho: %d)\n", mons);
        if (mons == 1) {
            Check("SO monitor principal + celular transmitindo: headset NAO e criado (nao cobre a tela)", hmds == 0);
            { auto st = ReadStatus(); Check("status.ini diz mode=idle e reason=monitor", st["mode"] == "idle" && st["reason"] == "monitor"); }
            Check("SO monitor principal: a porta UDP da pose foi solta", CanBindUdp(KBT_PORT_HEAD));
        } else {
            std::printf("  (cenario 5 so se aplica com 1 monitor; esta maquina tem %d: ignorado)\n", mons);
        }
    } else if (sc == 4) {
        Check("hmd_enabled=false: sem headset", hmds == 0);
        Check("hmd_enabled=false: status.ini diz mode=nohmd", WaitStatus("mode", "nohmd", 1000));
        Check("hmd_enabled=false: nao esperou o celular (< 1 s)", initSec < 1.0);
    }

    prov->Cleanup();
    phone.Stop();
    Check("Cleanup nao deixou threads para tras", ThreadCount() <= threadsBefore);
    Check("depois do Cleanup o status.ini foi apagado", ReadStatus().empty());
    Check("depois do Cleanup todas as portas UDP estao livres", CanBindUdp(KBT_PORT_HEAD) && CanBindUdp(KBT_PORT_PC) && CanBindUdp(KBT_PORT_PC_LEFT));
    std::printf("%s (cenario %d)\n", g_fail ? "FALHOU" : "OK", sc);
    return g_fail ? 1 : 0;
}
