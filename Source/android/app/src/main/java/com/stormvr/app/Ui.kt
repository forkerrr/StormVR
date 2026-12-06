package com.stormvr.app

import android.content.Context
import android.content.res.ColorStateList
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.Drawable
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.RippleDrawable
import android.graphics.drawable.StateListDrawable
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.HorizontalScrollView
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView

/**
 * Visual único do app: neutros quase pretos, UM destaque (violeta), cartões planos com contorno fino, ícones de linha (sem emoji),
 * texto em poucos tamanhos e feedback de toque em tudo que clica. As funções que as telas já usavam (title/card/section/label/button/
 * tile/row/input/tabs/page/round) continuam com a mesma assinatura: mudar este arquivo muda o app inteiro.
 */
object Ui {
    val BG = Color.rgb(11, 12, 16)
    val BG2 = BG                                   // sem degradê de fundo (nome mantido por compatibilidade)
    val CARD = Color.rgb(20, 22, 27)
    val CARD2 = Color.rgb(30, 33, 40)
    val ACCENT = Color.rgb(139, 92, 246)
    val ACCENT_DK = Color.rgb(109, 64, 217)
    val ACCENT_SOFT = Color.argb(40, 139, 92, 246)
    val OK = Color.rgb(52, 211, 153)
    val WARN = Color.rgb(251, 191, 36)
    val MUTED = Color.rgb(154, 160, 171)
    val DIM = Color.rgb(107, 114, 128)
    val STROKE = Color.argb(28, 255, 255, 255)

    private val MEDIUM = Typeface.create("sans-serif-medium", Typeface.NORMAL)

    fun dp(c: Context, v: Int) = (v * c.resources.displayMetrics.density).toInt()

    fun round(color: Int, radiusDp: Int, c: Context, stroke: Int = 0) = GradientDrawable().apply {
        setColor(color); cornerRadius = dp(c, radiusDp).toFloat(); if (stroke != 0) setStroke(dp(c, 1), stroke)
    }

    /** Fundo das telas: cor sólida. */
    fun screenBg() = GradientDrawable().apply { setColor(BG) }

    /** Mantido por compatibilidade: antes era um degradê, agora é o destaque liso. */
    fun gradient(c: Context, radiusDp: Int, from: Int = ACCENT_DK, to: Int = ACCENT) = round(to, radiusDp, c)

    /** Dá feedback de toque (ripple) a um fundo qualquer. */
    fun pressable(c: Context, content: Drawable, radiusDp: Int): Drawable {
        val mask = GradientDrawable().apply { setColor(Color.WHITE); cornerRadius = dp(c, radiusDp).toFloat() }
        return RippleDrawable(ColorStateList.valueOf(Color.argb(46, 255, 255, 255)), content, mask)
    }

    fun dot(color: Int) = GradientDrawable().apply { shape = GradientDrawable.OVAL; setColor(color) }

    fun icon(c: Context, icon: Icon, color: Int, sizeDp: Int): ImageView = ImageView(c).apply {
        setImageDrawable(IconDrawable(icon, color)); layoutParams = LinearLayout.LayoutParams(dp(c, sizeDp), dp(c, sizeDp))
    }

    /** Quadrado arredondado com o ícone dentro (cabeçalho de cartão e linhas de lista). */
    fun iconChip(c: Context, icon: Icon, sizeDp: Int = 38, filled: Boolean = false): View {
        val box = FrameLayout(c).apply { background = round(if (filled) ACCENT else ACCENT_SOFT, 11, c) }
        val s = dp(c, (sizeDp * 0.54f).toInt())
        box.addView(ImageView(c).apply { setImageDrawable(IconDrawable(icon, if (filled) Color.WHITE else ACCENT)) },
            FrameLayout.LayoutParams(s, s, Gravity.CENTER))
        box.layoutParams = LinearLayout.LayoutParams(dp(c, sizeDp), dp(c, sizeDp))
        return box
    }

    /** Botão redondo só com ícone (voltar, engrenagem, apoiar). */
    fun iconButton(c: Context, icon: Icon, description: String, sizeDp: Int = 40, onClick: () -> Unit): View {
        val box = FrameLayout(c).apply {
            background = pressable(c, round(CARD2, sizeDp / 2, c, STROKE), sizeDp / 2)
            isClickable = true; contentDescription = description; setOnClickListener { onClick() }
        }
        val s = dp(c, (sizeDp * 0.5f).toInt())
        box.addView(ImageView(c).apply { setImageDrawable(IconDrawable(icon, Color.WHITE)) }, FrameLayout.LayoutParams(s, s, Gravity.CENTER))
        box.layoutParams = LinearLayout.LayoutParams(dp(c, sizeDp), dp(c, sizeDp))
        return box
    }

    fun title(c: Context, t: String, sub: String? = null) = LinearLayout(c).apply {
        orientation = LinearLayout.VERTICAL; setPadding(0, dp(c, 4), 0, dp(c, 12))
        addView(TextView(c).apply { text = Icon.strip(t); textSize = 24f; setTextColor(Color.WHITE); typeface = MEDIUM })
        if (sub != null) addView(TextView(c).apply { text = sub; textSize = 13.5f; setTextColor(MUTED); setPadding(0, dp(c, 3), 0, 0); setLineSpacing(0f, 1.1f) })
    }

    fun card(c: Context) = LinearLayout(c).apply {
        orientation = LinearLayout.VERTICAL; background = round(CARD, 16, c, STROKE); setPadding(dp(c, 16), dp(c, 14), dp(c, 16), dp(c, 14))
        layoutParams = LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(c, 12) }
    }

    /** Cartão com cabeçalho: ícone (o emoji recebido vira o ícone de linha equivalente) + título + explicação curta. */
    fun section(c: Context, emoji: String, title: String, sub: String? = null): LinearLayout {
        val card = card(c)
        val head = LinearLayout(c).apply { orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL }
        val ic = Icon.forEmoji(emoji)
        if (ic != null) head.addView(iconChip(c, ic, 36))
        val col = LinearLayout(c).apply { orientation = LinearLayout.VERTICAL; setPadding(if (ic != null) dp(c, 12) else 0, 0, 0, 0) }
        col.addView(TextView(c).apply { text = Icon.strip(title); textSize = 16f; setTextColor(Color.WHITE); typeface = MEDIUM })
        if (sub != null) col.addView(TextView(c).apply { text = sub; textSize = 12.5f; setTextColor(MUTED); setLineSpacing(0f, 1.08f) })
        head.addView(col, LinearLayout.LayoutParams(0, -2, 1f))
        card.addView(head)
        return card
    }

    fun label(c: Context, t: String, size: Float = 13f, color: Int = MUTED) = TextView(c).apply {
        text = t; textSize = size; setTextColor(color); setPadding(0, dp(c, 8), 0, dp(c, 2)); setLineSpacing(0f, 1.1f)
    }

    /** Título pequeno de grupo (ex.: "ABRIR"). */
    fun groupLabel(c: Context, t: String) = TextView(c).apply {
        text = t.uppercase(); textSize = 11.5f; setTextColor(DIM); typeface = MEDIUM; letterSpacing = 0.08f
        setPadding(dp(c, 4), dp(c, 6), 0, dp(c, 8))
    }

    fun button(c: Context, t: String, primary: Boolean = false, onClick: () -> Unit) = Button(c).apply {
        text = Icon.strip(t); isAllCaps = false; textSize = 15f; setTextColor(Color.WHITE); stateListAnimator = null; typeface = MEDIUM
        minHeight = dp(c, 48); minimumHeight = dp(c, 48)
        background = pressable(c, if (primary) round(ACCENT, 12, c) else round(CARD2, 12, c, STROKE), 12)
        setPadding(dp(c, 16), dp(c, 12), dp(c, 16), dp(c, 12))
        layoutParams = LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(c, 8) }
        setOnClickListener { onClick() }
    }

    /** Fundo de um segmento de controle segmentado (ex.: 3DoF | 6DoF): [left] arredonda só o lado esquerdo, senão só o direito. */
    fun segment(c: Context, on: Boolean, left: Boolean): Drawable {
        val r = dp(c, 12).toFloat()
        val shape = GradientDrawable().apply {
            setColor(if (on) ACCENT else CARD2)
            cornerRadii = if (left) floatArrayOf(r, r, 0f, 0f, 0f, 0f, r, r) else floatArrayOf(0f, 0f, r, r, r, r, 0f, 0f)
            if (!on) setStroke(dp(c, 1), STROKE)
        }
        return RippleDrawable(ColorStateList.valueOf(Color.argb(46, 255, 255, 255)), shape, null)
    }

    /** Linha de lista: ícone, título, uma linha de apoio e seta. Vários [listRow] ficam juntos em um [listGroup]. */
    fun listRow(c: Context, emoji: String, title: String, sub: String, highlight: Boolean = false, onClick: () -> Unit) = LinearLayout(c).apply {
        orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL
        setPadding(dp(c, 14), dp(c, 12), dp(c, 12), dp(c, 12)); isClickable = true
        background = pressable(c, GradientDrawable().apply { setColor(Color.TRANSPARENT) }, 16)
        Icon.forEmoji(emoji)?.let { addView(iconChip(c, it, 40, highlight)) }
        val col = LinearLayout(c).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(c, 14), 0, dp(c, 8), 0) }
        col.addView(TextView(c).apply { text = title; textSize = 15.5f; setTextColor(Color.WHITE); typeface = MEDIUM })
        col.addView(TextView(c).apply { text = sub; textSize = 12.5f; setTextColor(MUTED) })
        addView(col, LinearLayout.LayoutParams(0, -2, 1f))
        addView(icon(c, Icon.CHEVRON, DIM, 18))
        setOnClickListener { onClick() }
    }

    /** Um cartão só com várias linhas separadas por filetes finos (no lugar de vários quadros grandes). */
    fun listGroup(c: Context, rows: List<View>) = LinearLayout(c).apply {
        orientation = LinearLayout.VERTICAL; background = round(CARD, 16, c, STROKE)
        layoutParams = LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(c, 12) }
        for ((i, r) in rows.withIndex()) {
            if (i > 0) addView(View(c).apply { setBackgroundColor(STROKE) }, LinearLayout.LayoutParams(-1, dp(c, 1)).apply { leftMargin = dp(c, 68) })
            addView(r, LinearLayout.LayoutParams(-1, -2))
        }
    }

    /** Quadro (mantido por compatibilidade): ícone, título e uma linha. */
    fun tile(c: Context, emoji: String, title: String, sub: String, highlight: Boolean = false, onClick: () -> Unit) = LinearLayout(c).apply {
        orientation = LinearLayout.VERTICAL; gravity = Gravity.START
        background = pressable(c, if (highlight) round(ACCENT, 16, c) else round(CARD, 16, c, STROKE), 16)
        setPadding(dp(c, 14), dp(c, 14), dp(c, 14), dp(c, 14)); isClickable = true
        Icon.forEmoji(emoji)?.let { addView(iconChip(c, it, 36, highlight)) }
        addView(TextView(c).apply { text = title; textSize = 15f; setTextColor(Color.WHITE); setPadding(0, dp(c, 10), 0, 0); typeface = MEDIUM })
        addView(TextView(c).apply { text = sub; textSize = 12f; setTextColor(if (highlight) Color.argb(220, 255, 255, 255) else MUTED); setPadding(0, dp(c, 2), 0, 0) })
        setOnClickListener { onClick() }
    }

    /** Linha com [n] quadros iguais lado a lado. */
    fun row(c: Context, vararg tiles: View) = LinearLayout(c).apply {
        orientation = LinearLayout.HORIZONTAL
        for ((i, t) in tiles.withIndex()) addView(t, LinearLayout.LayoutParams(0, -1, 1f).apply { if (i > 0) leftMargin = dp(c, 10) })
        layoutParams = LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(c, 10) }
    }

    fun input(c: Context, hint: String, value: String, number: Boolean = false) = EditText(c).apply {
        setText(value); this.hint = hint; setTextColor(Color.WHITE); setHintTextColor(DIM); textSize = 16f
        inputType = if (number) InputType.TYPE_CLASS_NUMBER else (InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_URI)
        background = StateListDrawable().apply {
            addState(intArrayOf(android.R.attr.state_focused), round(CARD2, 12, c, ACCENT))
            addState(intArrayOf(), round(CARD2, 12, c, STROKE))
        }
        setPadding(dp(c, 14), dp(c, 12), dp(c, 14), dp(c, 12))
        layoutParams = LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(c, 4) }
    }

    /**
     * Abas em pílulas. Sem [header]: cada página rola sozinha embaixo das abas.
     * Com [header]: o cabeçalho, as abas e a página formam UMA lista que rola junto, deixando a tela inteira para o conteúdo.
     * Os emojis dos títulos das abas são removidos.
     */
    fun tabs(c: Context, items: List<Pair<String, View>>, startIndex: Int = 0, header: View? = null): View {
        val col = LinearLayout(c).apply { orientation = LinearLayout.VERTICAL }
        val bar = LinearLayout(c).apply { orientation = LinearLayout.HORIZONTAL; setPadding(dp(c, 2), dp(c, 4), dp(c, 2), dp(c, 10)) }
        val hs = HorizontalScrollView(c).apply { isHorizontalScrollBarEnabled = false; addView(bar) }
        val body = FrameLayout(c)
        val pills = ArrayList<TextView>(); val pages = ArrayList<View>()
        fun select(i: Int) {
            for (k in pills.indices) {
                val on = k == i
                pages[k].visibility = if (on) View.VISIBLE else View.GONE
                pills[k].background = if (on) round(ACCENT, 18, c) else round(CARD2, 18, c, STROKE)
                pills[k].setTextColor(if (on) Color.WHITE else MUTED)
            }
        }
        for ((i, item) in items.withIndex()) {
            val pill = TextView(c).apply {
                text = Icon.strip(item.first); textSize = 13.5f; gravity = Gravity.CENTER; setSingleLine(true)
                setPadding(dp(c, 16), dp(c, 8), dp(c, 16), dp(c, 8)); isClickable = true; typeface = MEDIUM
                setOnClickListener { select(i) }
            }
            pills.add(pill)
            bar.addView(pill, LinearLayout.LayoutParams(-2, -2).apply { rightMargin = dp(c, 8) })
            if (header == null) {
                val sv = ScrollView(c).apply { addView(item.second); isVerticalScrollBarEnabled = false }
                pages.add(sv)
                body.addView(sv, FrameLayout.LayoutParams(-1, -1))
            } else {
                pages.add(item.second)
                body.addView(item.second, FrameLayout.LayoutParams(-1, -2))
            }
        }
        select(startIndex.coerceIn(0, (items.size - 1).coerceAtLeast(0)))
        if (header == null) {
            col.addView(hs, LinearLayout.LayoutParams(-1, -2))
            col.addView(body, LinearLayout.LayoutParams(-1, 0, 1f))
            return col
        }
        (header.parent as? ViewGroup)?.removeView(header)
        col.addView(header, LinearLayout.LayoutParams(-1, -2))
        col.addView(hs, LinearLayout.LayoutParams(-1, -2))
        col.addView(body, LinearLayout.LayoutParams(-1, -2))
        return ScrollView(c).apply { isVerticalScrollBarEnabled = false; addView(col, ViewGroup.LayoutParams(-1, -2)) }
    }

    fun page(c: Context) = LinearLayout(c).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(c, 2), dp(c, 4), dp(c, 2), dp(c, 24)) }

    fun gravityCenter(v: TextView) { v.gravity = Gravity.CENTER }
    fun hide(v: View) { v.visibility = View.GONE }
}
