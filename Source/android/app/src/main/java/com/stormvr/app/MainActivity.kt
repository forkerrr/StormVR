package com.stormvr.app

import android.Manifest
import android.app.Activity
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.view.WindowManager
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.Switch
import android.widget.TextView
import android.widget.Toast

/** Tela inicial do StormVR: conectar ao PC (3DoF/6DoF) e atalhos grandes; ajustes na engrenagem ⚙ (SettingsActivity). */
class MainActivity : Activity() {
    private lateinit var prefs: Prefs
    private lateinit var etHost: EditText
    private lateinit var btn3: Button
    private lateinit var btn6: Button
    private lateinit var btnStart: Button
    private lateinit var tvHint: TextView
    private lateinit var btnFind: Button
    private lateinit var dot: View
    private lateinit var tvStatus: TextView
    private val ui = Handler(Looper.getMainLooper())
    private val poll = object : Runnable {
        override fun run() { refreshStatus(); ui.postDelayed(this, 300) }
    }


    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        prefs = Prefs(this)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        setContentView(buildUi())
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED)
            requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 3)   // notificação do serviço em segundo plano
    }

    override fun onResume() {
        if (!autoSearched && prefs.host.isBlank()) { autoSearched = true; ui.post { findPc(false) } }   // primeira vez: acha o PC sozinho
        super.onResume(); ui.post(poll)
        BtForward.host = prefs.host; BtForward.enabled = prefs.btForward
        if (prefs.btForward) ControllerHub.start(this)
        refreshMode()
    }
    override fun onPause() { super.onPause(); ui.removeCallbacks(poll) }

    private fun buildUi(): View {
        val c = this
        fun dp(v: Int) = Ui.dp(c, v)
        val medium = android.graphics.Typeface.create("sans-serif-medium", android.graphics.Typeface.NORMAL)
        val root = LinearLayout(c).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(16), dp(8), dp(16), dp(24)); background = Ui.screenBg() }

        // ---- topo: logo, nome, apoiar e configurações
        val top = LinearLayout(c).apply { orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL; setPadding(dp(2), dp(4), 0, dp(16)) }
        top.addView(android.widget.ImageView(c).apply { setImageResource(R.mipmap.ic_launcher) }, LinearLayout.LayoutParams(dp(40), dp(40)))
        val names = LinearLayout(c).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(12), 0, 0, 0) }
        names.addView(TextView(c).apply { text = "StormVR"; textSize = 22f; setTextColor(Color.WHITE); typeface = medium })
        names.addView(TextView(c).apply { text = "Seu celular como headset e controles"; textSize = 12.5f; setTextColor(Ui.MUTED) })
        top.addView(names, LinearLayout.LayoutParams(0, -2, 1f))
        top.addView(Ui.iconButton(c, Icon.HEART, "Apoiar o projeto") {
            startActivity(Intent(c, SettingsActivity::class.java).putExtra(SettingsActivity.EXTRA_TAB, 5))
        }, LinearLayout.LayoutParams(dp(40), dp(40)).apply { rightMargin = dp(8) })
        top.addView(Ui.iconButton(c, Icon.SETTINGS, "Configurações") { startActivity(Intent(c, SettingsActivity::class.java)) },
            LinearLayout.LayoutParams(dp(40), dp(40)))
        root.addView(top)

        // ---- conexão com o PC: estado, IP, 3DoF/6DoF e o botão principal
        val conn = Ui.card(c)
        val statusRow = LinearLayout(c).apply { orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL; setPadding(0, 0, 0, dp(6)) }
        dot = View(c).apply { background = Ui.dot(Ui.DIM) }
        statusRow.addView(dot, LinearLayout.LayoutParams(dp(10), dp(10)).apply { rightMargin = dp(10) })
        tvStatus = TextView(c).apply { textSize = 14f; setTextColor(Color.WHITE); setLineSpacing(0f, 1.1f) }
        statusRow.addView(tvStatus, LinearLayout.LayoutParams(0, -2, 1f))
        conn.addView(statusRow)
        conn.addView(Ui.label(c, "IP do PC (onde roda o SteamVR)", 12.5f, Ui.MUTED))
        etHost = Ui.input(c, "ex.: 192.168.100.108", prefs.host)
        conn.addView(etHost, LinearLayout.LayoutParams(-1, -2))
        btnFind = Ui.button(c, "Procurar PC na rede") { findPc(true) }
        conn.addView(btnFind, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(8); bottomMargin = dp(10) })
        conn.addView(Ui.label(c, "Rastreamento da cabeça", 12.5f, Ui.MUTED))
        val seg = LinearLayout(c).apply { orientation = LinearLayout.HORIZONTAL }
        btn3 = Ui.button(c, "3DoF") { setMode(false) }
        btn6 = Ui.button(c, "6DoF") { setMode(true) }
        seg.addView(btn3, LinearLayout.LayoutParams(0, -2, 1f))
        seg.addView(btn6, LinearLayout.LayoutParams(0, -2, 1f))
        conn.addView(seg, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(2) })
        tvHint = Ui.label(c, "", 12f, Ui.MUTED)
        conn.addView(tvHint)
        btnStart = Ui.button(c, "Iniciar rastreamento", primary = true) { toggle() }
        conn.addView(btnStart, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(10) })
        root.addView(conn)

        // ---- atalhos: uma lista só, no lugar de seis quadros grandes
        root.addView(Ui.groupLabel(c, "Abrir"))
        root.addView(Ui.listGroup(c, listOf(
            Ui.listRow(c, "🥽", "Sala VR", "Navegador, TV e mãos", highlight = true) { startActivity(Intent(c, com.stormvr.app.vrroom.VrRoomActivity::class.java)) },
            Ui.listRow(c, "⚔", "StormSaber", "Jogo de sabres") { startActivity(Intent(c, StormSaberActivity::class.java)) },
            Ui.listRow(c, "🕹", "Modo controle", "Este celular vira controle") { startActivity(Intent(c, ControllerActivity::class.java)) },
            Ui.listRow(c, "📺", "Moonlight", "Espelhar a tela do PC") { startActivity(Intent(c, com.stormvr.app.moonlight.MoonlightActivity::class.java)) },
            Ui.listRow(c, "📱", "Aplicativos", "Apps do Android na Sala VR") { startActivity(Intent(c, com.stormvr.app.applauncher.AppLauncherActivity::class.java)) },
            Ui.listRow(c, "🎮", "Gamepad", "Mapear os botões") { startActivity(Intent(c, GamepadMapActivity::class.java)) })))
        return ScrollView(c).apply { addView(root); background = Ui.screenBg(); isVerticalScrollBarEnabled = false }
    }

    /** 3DoF e 6DoF são exclusivos: escolher um desliga o outro (um só emissor de cabeça por vez). */
    private fun setMode(six: Boolean) {
        if (prefs.sixDof == six) return
        prefs.sixDof = six
        if (six && PoseService.State.running) stopService3dof()          // 6DoF usa a câmera (tela do app); o serviço 3DoF não pode continuar junto
        refreshMode()
    }

    private var finding = false
    private var autoSearched = false

    /** Acha o PC pela rede (o StormVR do PC responde a um broadcast): sem digitar IP. [manual] = o usuário tocou no botão. */
    private fun findPc(manual: Boolean) {
        if (finding) return
        finding = true
        btnFind.isEnabled = false; btnFind.text = "Procurando…"
        Thread {
            val pcs = Discovery.find()
            runOnUiThread {
                finding = false
                if (isFinishing || isDestroyed) return@runOnUiThread
                btnFind.isEnabled = true; btnFind.text = "Procurar PC na rede"
                when {
                    pcs.isEmpty() -> if (manual) Toast.makeText(this,
                        "Nenhum PC encontrado. Confira se o StormVR está aberto no PC (ícone na bandeja) e se os dois estão no mesmo Wi-Fi.", Toast.LENGTH_LONG).show()
                    pcs.size == 1 -> useHost(pcs[0])
                    else -> android.app.AlertDialog.Builder(this).setTitle("Escolha o PC")
                        .setItems(pcs.map { "${it.name}  (${it.ip})" }.toTypedArray()) { _, i -> useHost(pcs[i]) }.show()
                }
            }
        }.start()
    }

    private fun useHost(pc: FoundPc) {
        etHost.setText(pc.ip); prefs.host = pc.ip
        if (prefs.port != pc.pose) prefs.port = pc.pose
        Toast.makeText(this, "PC encontrado: ${pc.name}", Toast.LENGTH_SHORT).show()
    }

    private var lastModeKey = ""
    private var lastDotColor = 0

    private fun refreshMode() {
        val six = prefs.sixDof
        val key = "$six|${PoseService.State.running}"
        if (key == lastModeKey) return                    // roda a cada 300 ms: só refaz os fundos quando algo mudou
        lastModeKey = key
        fun style(b: Button, on: Boolean, left: Boolean) { b.background = Ui.segment(this, on, left); b.setTextColor(if (on) Color.WHITE else Ui.MUTED) }
        style(btn3, !six, true); style(btn6, six, false)
        btn3.text = "3DoF"; btn6.text = "6DoF"
        tvHint.text = if (six) "6DoF: posição, rotação e mãos pela câmera (ARCore). Deixe o app aberto e a tela ligada."
                      else "3DoF: só rotação, pelo giroscópio. Funciona em segundo plano e com a tela apagada."
        btnStart.text = if (six) "Abrir rastreamento 6DoF" else if (PoseService.State.running) "Parar rastreamento 3DoF" else "Iniciar rastreamento 3DoF"
    }

    private fun stopService3dof() {
        startService(Intent(this, PoseService::class.java).setAction(PoseService.ACTION_STOP))
    }

    private fun toggle() {
        val host = etHost.text.toString().trim()
        if (host.isEmpty()) { Toast.makeText(this, "Informe o IP do PC.", Toast.LENGTH_SHORT).show(); return }
        prefs.host = host
        if (prefs.sixDof) {
            if (PoseService.State.running) stopService3dof()
            startActivity(Intent(this, com.stormvr.app.vrroom.VrRoomActivity::class.java)
                .putExtra(com.stormvr.app.vrroom.VrRoomActivity.EXTRA_TRACK_ONLY, true))
        } else {
            if (PoseService.State.running) stopService3dof()
            else {
                val i = Intent(this, PoseService::class.java)
                if (Build.VERSION.SDK_INT >= 26) startForegroundService(i) else startService(i)
            }
        }
        ui.postDelayed({ refreshMode() }, 400)
    }

    private fun refreshStatus() {
        if (!::tvStatus.isInitialized) return
        val six = prefs.sixDof
        refreshMode()
        val text = when {
            prefs.host.isBlank() -> "Informe o IP do PC para começar."
            six -> "PC ${prefs.host}:${prefs.port} · modo 6DoF"
            PoseService.State.running -> {
                val v = FloatArray(4)
                val ok = PoseService.State.service?.snapshot(v) == true
                "Enviando para ${prefs.host}:${prefs.port}" + (if (ok) " · %.0f pacotes/s".format(v[0]) else "") +
                    (if (PoseService.State.error.isNotEmpty()) "\n" + PoseService.State.error else "")
            }
            else -> "PC ${prefs.host}:${prefs.port} · parado"
        }
        if (tvStatus.text.toString() != text) tvStatus.text = text
        val color = if (!six && PoseService.State.running) Ui.OK else Ui.DIM
        if (color != lastDotColor) { lastDotColor = color; dot.background = Ui.dot(color) }
    }
}
