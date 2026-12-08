package com.stormvr.app

import android.graphics.Canvas
import android.graphics.ColorFilter
import android.graphics.Paint
import android.graphics.Path
import android.graphics.PixelFormat
import android.graphics.RectF
import android.graphics.drawable.Drawable

enum class Icon {
    HEADSET, SABER, GAMEPAD, PHONE, CAST, MONITOR, APPS, SETTINGS, HEART, WIFI, LOCK, COMPASS, PIN, SLIDERS, PEN, TARGET, BUTTONS,
    GLOBE, HEADPHONES, PERSON, CAMERA, MUSIC, CHECK, WARN, CLOSE, MENU, HOME, CHEVRON, BACK;

    companion object {
        private val MAP: Map<String, Icon> = mapOf(
            "🥽" to Icon.HEADSET, "⚔" to Icon.SABER, "🕹" to Icon.PHONE, "🎮" to Icon.GAMEPAD, "📺" to Icon.CAST, "🖥" to Icon.MONITOR,
            "📱" to Icon.APPS, "⚙" to Icon.SETTINGS, "💜" to Icon.HEART, "📡" to Icon.WIFI, "📶" to Icon.WIFI, "🔐" to Icon.LOCK,
            "🧭" to Icon.COMPASS, "🔭" to Icon.COMPASS, "📍" to Icon.PIN, "🎚" to Icon.SLIDERS, "📐" to Icon.SLIDERS, "✒" to Icon.PEN,
            "✏" to Icon.PEN, "🎯" to Icon.TARGET, "🔘" to Icon.BUTTONS, "🌐" to Icon.GLOBE, "🎧" to Icon.HEADPHONES, "🧍" to Icon.PERSON,
            "✋" to Icon.PERSON, "📸" to Icon.CAMERA, "🎵" to Icon.MUSIC, "♪" to Icon.MUSIC, "✓" to Icon.CHECK, "✔" to Icon.CHECK,
            "✅" to Icon.CHECK, "⚠" to Icon.WARN, "✕" to Icon.CLOSE, "✖" to Icon.CLOSE, "☰" to Icon.MENU, "⌂" to Icon.HOME
        )
        private val LEADING = Regex("^[\\p{So}\\p{Sk}\\uFE0F\\u200D\\s]+")

        /** Ícone equivalente ao emoji que abre o texto (ou ao próprio emoji passado), ou null. */
        fun forEmoji(s: String): Icon? {
            val t = s.trim().replace("\uFE0F", "")
            MAP[t]?.let { return it }
            val lead = LEADING.find(s)?.value?.replace("\uFE0F", "")?.trim() ?: return null
            return MAP[lead] ?: MAP[lead.take(2)] ?: MAP[lead.take(1)]
        }

        /** Tira os emojis do começo do texto (se sobrar algo): "📡 Conexão" vira "Conexão". */
        fun strip(s: String): String {
            val r = LEADING.replaceFirst(s, "")
            return if (r.isBlank()) s else r
        }
    }
}

/**
 * Ícones de linha desenhados em código (grade 24x24, traço 1,8, pontas redondas): nítidos em qualquer densidade, de uma cor só,
 * sem arquivos de imagem e sem emoji. [IconDrawable] pinta qualquer [Icon] na cor pedida.
 */
class IconDrawable(private val icon: Icon, color: Int, private val stroke: Float = 1.8f) : Drawable() {
    private val line = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE; strokeCap = Paint.Cap.ROUND; strokeJoin = Paint.Join.ROUND; this.color = color
    }
    private val fill = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.FILL; this.color = color }
    private val blade = Paint(fill).apply { style = Paint.Style.STROKE; strokeWidth = 3.4f; strokeCap = Paint.Cap.ROUND }   // lamina do sabre (criado uma vez, nao a cada draw)

    override fun draw(canvas: Canvas) {
        val b = bounds
        if (b.isEmpty) return
        val s = minOf(b.width(), b.height()) / 24f
        canvas.save()
        canvas.translate(b.left + (b.width() - 24f * s) / 2f, b.top + (b.height() - 24f * s) / 2f)
        canvas.scale(s, s)
        line.strokeWidth = stroke
        paintIcon(canvas)
        canvas.restore()
    }

    private fun rr(c: Canvas, l: Float, t: Float, r: Float, b: Float, rad: Float) = c.drawRoundRect(l, t, r, b, rad, rad, line)

    private fun poly(c: Canvas, vararg p: Float) {
        val path = Path(); path.moveTo(p[0], p[1])
        var i = 2
        while (i < p.size) { path.lineTo(p[i], p[i + 1]); i += 2 }
        c.drawPath(path, line)
    }

    private fun paintIcon(c: Canvas) {
        when (icon) {
            Icon.HEADSET -> {
                rr(c, 2.5f, 7f, 21.5f, 17f, 4f)
                val p = Path(); p.moveTo(9.5f, 17f); p.quadTo(12f, 13.5f, 14.5f, 17f); c.drawPath(p, line)
                c.drawLine(6.5f, 7f, 7.5f, 4.8f, line); c.drawLine(17.5f, 7f, 16.5f, 4.8f, line)
            }
            Icon.SABER -> {
                c.drawLine(10f, 14f, 19f, 5f, blade)                       // lamina grossa
                c.drawLine(6.4f, 13.2f, 10.8f, 17.6f, line)                // guarda
                c.drawLine(8.6f, 15.4f, 4.6f, 19.4f, line)                 // punho
            }
            Icon.GAMEPAD -> {
                rr(c, 2.5f, 7.5f, 21.5f, 17.5f, 5f)
                c.drawLine(8f, 10.4f, 8f, 14.6f, line); c.drawLine(5.9f, 12.5f, 10.1f, 12.5f, line)
                c.drawCircle(15.5f, 11.3f, 1.15f, fill); c.drawCircle(18.2f, 13.8f, 1.15f, fill)
            }
            Icon.PHONE -> {
                rr(c, 6.5f, 2.5f, 17.5f, 21.5f, 3f)
                c.drawLine(10.5f, 18.5f, 13.5f, 18.5f, line)
            }
            Icon.CAST -> {
                rr(c, 3f, 4.5f, 21f, 16f, 2.5f)
                val p = Path(); p.moveTo(10.2f, 7.8f); p.lineTo(15f, 10.25f); p.lineTo(10.2f, 12.7f); p.close(); c.drawPath(p, line)
                c.drawLine(8.5f, 20f, 15.5f, 20f, line); c.drawLine(12f, 16f, 12f, 20f, line)
            }
            Icon.MONITOR -> {
                rr(c, 3f, 4.5f, 21f, 16f, 2.5f)
                c.drawLine(8.5f, 20f, 15.5f, 20f, line); c.drawLine(12f, 16f, 12f, 20f, line)
            }
            Icon.APPS -> {
                rr(c, 4f, 4f, 10.5f, 10.5f, 2f); rr(c, 13.5f, 4f, 20f, 10.5f, 2f)
                rr(c, 4f, 13.5f, 10.5f, 20f, 2f); rr(c, 13.5f, 13.5f, 20f, 20f, 2f)
            }
            Icon.SETTINGS -> {
                c.drawCircle(12f, 12f, 3f, line); c.drawCircle(12f, 12f, 7.2f, line)
                for (k in 0 until 8) {
                    val a = Math.toRadians(k * 45.0)
                    val cs = Math.cos(a).toFloat(); val sn = Math.sin(a).toFloat()
                    c.drawLine(12f + cs * 7.2f, 12f + sn * 7.2f, 12f + cs * 9.8f, 12f + sn * 9.8f, line)
                }
            }
            Icon.HEART -> {
                val p = Path()
                p.moveTo(12f, 20f)
                p.cubicTo(4f, 14.2f, 3f, 9.6f, 6f, 7f)
                p.cubicTo(8.4f, 5f, 11f, 6.4f, 12f, 8.6f)
                p.cubicTo(13f, 6.4f, 15.6f, 5f, 18f, 7f)
                p.cubicTo(21f, 9.6f, 20f, 14.2f, 12f, 20f)
                p.close(); c.drawPath(p, line)
            }
            Icon.WIFI -> {
                for (r in floatArrayOf(4.5f, 8.5f, 12.5f)) c.drawArc(RectF(12f - r, 18f - r, 12f + r, 18f + r), 225f, 90f, false, line)
                c.drawCircle(12f, 18.2f, 1.3f, fill)
            }
            Icon.LOCK -> {
                rr(c, 5f, 11f, 19f, 21f, 2.5f)
                val p = Path(); p.moveTo(8f, 11f); p.lineTo(8f, 8f); p.arcTo(RectF(8f, 4f, 16f, 12f), 180f, 180f); p.lineTo(16f, 11f)
                c.drawPath(p, line)
            }
            Icon.COMPASS -> {
                c.drawCircle(12f, 12f, 9f, line)
                val p = Path(); p.moveTo(15.8f, 8.2f); p.lineTo(13.6f, 13.6f); p.lineTo(8.2f, 15.8f); p.lineTo(10.4f, 10.4f); p.close()
                c.drawPath(p, line)
            }
            Icon.PIN -> {
                val p = Path()
                p.moveTo(12f, 21f)
                p.cubicTo(8f, 17.2f, 5f, 13.6f, 5f, 10f)
                p.arcTo(RectF(5f, 3f, 19f, 17f), 180f, 180f)
                p.cubicTo(19f, 13.6f, 16f, 17.2f, 12f, 21f)
                p.close(); c.drawPath(p, line)
                c.drawCircle(12f, 10f, 2.4f, line)
            }
            Icon.SLIDERS -> {
                c.drawLine(4f, 6f, 20f, 6f, line); c.drawLine(4f, 12f, 20f, 12f, line); c.drawLine(4f, 18f, 20f, 18f, line)
                c.drawCircle(9f, 6f, 2.2f, fill); c.drawCircle(15f, 12f, 2.2f, fill); c.drawCircle(8f, 18f, 2.2f, fill)
            }
            Icon.PEN -> {
                poly(c, 4f, 20f, 5f, 15f, 16f, 4f, 20f, 8f, 9f, 19f, 4f, 20f)
                c.drawLine(13.5f, 6.5f, 17.5f, 10.5f, line)
            }
            Icon.TARGET -> {
                c.drawCircle(12f, 12f, 9f, line); c.drawCircle(12f, 12f, 5f, line); c.drawCircle(12f, 12f, 1.4f, fill)
            }
            Icon.BUTTONS -> {
                c.drawCircle(12f, 12f, 9f, line); c.drawCircle(12f, 12f, 3.2f, fill)
            }
            Icon.GLOBE -> {
                c.drawCircle(12f, 12f, 9f, line); c.drawOval(RectF(8f, 3f, 16f, 21f), line); c.drawLine(3f, 12f, 21f, 12f, line)
            }
            Icon.HEADPHONES -> {
                val p = Path(); p.moveTo(4f, 15f); p.lineTo(4f, 12f); p.arcTo(RectF(4f, 4f, 20f, 20f), 180f, 180f); p.lineTo(20f, 15f)
                c.drawPath(p, line); rr(c, 3f, 14f, 7.5f, 20.5f, 2f); rr(c, 16.5f, 14f, 21f, 20.5f, 2f)
            }
            Icon.PERSON -> {
                c.drawCircle(12f, 7.5f, 3.5f, line)
                val p = Path(); p.moveTo(5f, 21f); p.cubicTo(5f, 15.5f, 8.5f, 13f, 12f, 13f); p.cubicTo(15.5f, 13f, 19f, 15.5f, 19f, 21f)
                c.drawPath(p, line)
            }
            Icon.CAMERA -> {
                rr(c, 3f, 7f, 21f, 19f, 3f); c.drawCircle(12f, 13f, 3.5f, line)
                poly(c, 9f, 7f, 10.5f, 4.5f, 13.5f, 4.5f, 15f, 7f)
            }
            Icon.MUSIC -> {
                poly(c, 9f, 17.5f, 9f, 6f, 19f, 4f, 19f, 15.5f)
                c.drawCircle(6.5f, 17.5f, 2.5f, line); c.drawCircle(16.5f, 15.5f, 2.5f, line)
            }
            Icon.CHECK -> poly(c, 5f, 12.5f, 10f, 17f, 19f, 7f)
            Icon.WARN -> {
                val p = Path(); p.moveTo(12f, 4f); p.lineTo(21.5f, 20f); p.lineTo(2.5f, 20f); p.close(); c.drawPath(p, line)
                c.drawLine(12f, 10f, 12f, 14.5f, line); c.drawCircle(12f, 17.2f, 0.9f, fill)
            }
            Icon.CLOSE -> { c.drawLine(6f, 6f, 18f, 18f, line); c.drawLine(18f, 6f, 6f, 18f, line) }
            Icon.MENU -> { c.drawLine(4f, 7f, 20f, 7f, line); c.drawLine(4f, 12f, 20f, 12f, line); c.drawLine(4f, 17f, 20f, 17f, line) }
            Icon.HOME -> {
                poly(c, 4f, 11f, 12f, 4f, 20f, 11f, 20f, 20f, 4f, 20f, 4f, 11f)
                poly(c, 10f, 20f, 10f, 14f, 14f, 14f, 14f, 20f)
            }
            Icon.CHEVRON -> poly(c, 9f, 6f, 15f, 12f, 9f, 18f)
            Icon.BACK -> poly(c, 15f, 6f, 9f, 12f, 15f, 18f)
        }
    }

    override fun setAlpha(alpha: Int) { line.alpha = alpha; fill.alpha = alpha; blade.alpha = alpha }
    override fun setColorFilter(colorFilter: ColorFilter?) { line.colorFilter = colorFilter; fill.colorFilter = colorFilter; blade.colorFilter = colorFilter }
    @Suppress("OVERRIDE_DEPRECATION")
    override fun getOpacity(): Int = PixelFormat.TRANSLUCENT
}
