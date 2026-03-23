import os
import re
import psycopg2
from datetime import datetime, timedelta
from io import BytesIO

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder, CommandHandler, MessageHandler,
    CallbackQueryHandler, ContextTypes, filters, ConversationHandler
)

# ─── CONFIG ───────────────────────────────────────────────────────────────────
TOKEN        = os.environ["TELEGRAM_BOT_TOKEN"]
DATABASE_URL = os.environ["DATABASE_URL"]  # Render lo inyecta automático

ESPERANDO_PARTIDA = 1

# ─── BASE DE DATOS (PostgreSQL) ────────────────────────────────────────────────
def get_conn():
    return psycopg2.connect(DATABASE_URL, sslmode="require")

def init_db():
    with get_conn() as con:
        with con.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS partidas (
                    id        SERIAL PRIMARY KEY,
                    fecha     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    jugador1  TEXT NOT NULL,
                    puntos1   INTEGER NOT NULL,
                    jugador2  TEXT NOT NULL,
                    puntos2   INTEGER NOT NULL,
                    ganador   TEXT NOT NULL,
                    chat_id   TEXT NOT NULL
                )
            """)

def guardar_partida(chat_id, jugador1, puntos1, jugador2, puntos2):
    if puntos1 > puntos2:   ganador = jugador1
    elif puntos2 > puntos1: ganador = jugador2
    else:                   ganador = "Empate"
    with get_conn() as con:
        with con.cursor() as cur:
            cur.execute("""
                INSERT INTO partidas (jugador1, puntos1, jugador2, puntos2, ganador, chat_id)
                VALUES (%s, %s, %s, %s, %s, %s)
            """, (jugador1, puntos1, jugador2, puntos2, ganador, str(chat_id)))
    return ganador

def get_partidas(chat_id, desde: datetime):
    with get_conn() as con:
        with con.cursor() as cur:
            cur.execute("""
                SELECT fecha, jugador1, puntos1, jugador2, puntos2, ganador
                FROM partidas WHERE chat_id = %s AND fecha >= %s
                ORDER BY fecha ASC
            """, (str(chat_id), desde))
            return cur.fetchall()

def get_todos_jugadores(chat_id):
    with get_conn() as con:
        with con.cursor() as cur:
            cur.execute("""
                SELECT DISTINCT jugador1 FROM partidas WHERE chat_id = %s
                UNION
                SELECT DISTINCT jugador2 FROM partidas WHERE chat_id = %s
            """, (str(chat_id), str(chat_id)))
            return [r[0] for r in cur.fetchall()]

# ─── PARSEO DE PARTIDA ─────────────────────────────────────────────────────────
def parsear_partida(texto: str):
    texto = re.sub(r"[:\-,]", " ", texto.strip())
    partes = texto.split()
    if len(partes) != 4:
        return None
    nombre1, pts1, nombre2, pts2 = partes
    try:
        return nombre1.capitalize(), int(pts1), nombre2.capitalize(), int(pts2)
    except ValueError:
        return None

# ─── GRÁFICA ───────────────────────────────────────────────────────────────────
COLORES = ["#FF6B6B","#4ECDC4","#FFE66D","#A8E6CF",
           "#FF8B94","#45B7D1","#FFA07A","#98D8C8"]

def generar_grafica(chat_id, periodo: str) -> BytesIO | None:
    ahora = datetime.now()
    if   periodo == "dia":    desde = ahora.replace(hour=0,minute=0,second=0,microsecond=0); titulo = f"Hoy — {ahora.strftime('%d/%m/%Y')}"
    elif periodo == "semana": desde = ahora - timedelta(days=7); titulo = "Última semana"
    elif periodo == "mes":    desde = ahora.replace(day=1,hour=0,minute=0,second=0,microsecond=0); titulo = ahora.strftime("Mes de %B %Y")
    elif periodo == "año":    desde = ahora.replace(month=1,day=1,hour=0,minute=0,second=0,microsecond=0); titulo = f"Año {ahora.year}"
    else: return None

    partidas = get_partidas(chat_id, desde)
    if not partidas:
        return None

    victorias = {}; puntos_totales = {}; partidas_jugadas = {}
    for _, j1, p1, j2, p2, ganador in partidas:
        for j in [j1, j2]:
            victorias.setdefault(j, 0); puntos_totales.setdefault(j, 0); partidas_jugadas.setdefault(j, 0)
        victorias[j1]       += 1 if p1 > p2 else 0
        victorias[j2]       += 1 if p2 > p1 else 0
        puntos_totales[j1]  += p1; puntos_totales[j2] += p2
        partidas_jugadas[j1] += 1; partidas_jugadas[j2] += 1

    jugadores = sorted(victorias, key=lambda x: victorias[x], reverse=True)
    colores = COLORES[:len(jugadores)]

    fig, axes = plt.subplots(1, 3, figsize=(16, 6))
    fig.patch.set_facecolor("#0F0F1A")
    for ax in axes:
        ax.set_facecolor("#1A1A2E")
        ax.tick_params(colors="#CCCCDD", labelsize=9)
        for spine in ax.spines.values():
            spine.set_edgecolor("#333355")

    # Victorias
    ax = axes[0]
    bars = ax.bar(jugadores, [victorias[j] for j in jugadores], color=colores, width=0.5, zorder=3, edgecolor="#0F0F1A", linewidth=1.5)
    ax.set_title("🏆 Victorias", color="#EEEEFF", fontsize=13, pad=12, fontfamily="monospace", fontweight="bold")
    ax.set_ylabel("Victorias", color="#AAAACC", fontsize=9)
    ax.grid(axis="y", color="#333355", linestyle="--", alpha=0.5, zorder=0)
    for bar, val in zip(bars, [victorias[j] for j in jugadores]):
        ax.text(bar.get_x()+bar.get_width()/2, bar.get_height()+0.05, str(val), ha="center", va="bottom", color="white", fontsize=11, fontweight="bold", fontfamily="monospace")

    # Puntos totales
    ax = axes[1]
    y_pos = np.arange(len(jugadores))
    hbars = ax.barh(y_pos, [puntos_totales[j] for j in jugadores], color=colores, height=0.5, zorder=3, edgecolor="#0F0F1A", linewidth=1.5)
    ax.set_yticks(y_pos); ax.set_yticklabels(jugadores, color="#EEEEFF", fontsize=10, fontfamily="monospace")
    ax.set_title("🎯 Puntos totales", color="#EEEEFF", fontsize=13, pad=12, fontfamily="monospace", fontweight="bold")
    ax.grid(axis="x", color="#333355", linestyle="--", alpha=0.5, zorder=0)
    max_pts = max(puntos_totales.values()) if puntos_totales else 1
    for bar, val in zip(hbars, [puntos_totales[j] for j in jugadores]):
        ax.text(bar.get_width()+max_pts*0.02, bar.get_y()+bar.get_height()/2, str(val), ha="left", va="center", color="white", fontsize=10, fontweight="bold", fontfamily="monospace")

    # Pie
    ax = axes[2]
    wedges, texts, autotexts = ax.pie([partidas_jugadas[j] for j in jugadores], labels=jugadores, colors=colores, autopct="%1.0f%%", startangle=90, wedgeprops={"edgecolor":"#0F0F1A","linewidth":2})
    for t in texts: t.set_color("#EEEEFF"); t.set_fontsize(9); t.set_fontfamily("monospace")
    for at in autotexts: at.set_color("white"); at.set_fontsize(8); at.set_fontweight("bold")
    ax.set_title("⚔️ Partidas jugadas", color="#EEEEFF", fontsize=13, pad=12, fontfamily="monospace", fontweight="bold")

    fig.suptitle(f"🎲 DAMAS — {titulo}", color="#FFFFFF", fontsize=15, fontfamily="monospace", fontweight="bold", y=1.02)
    plt.tight_layout()
    buf = BytesIO()
    fig.savefig(buf, format="png", dpi=130, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig); buf.seek(0)
    return buf

# ─── HANDLERS ─────────────────────────────────────────────────────────────────
async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🎲 *Bot de Damas* 🎲\n\n"
        "➕ `/nueva Rommer 2 Buyon 3` — Registrar partida\n"
        "📊 `/stats` — Ver gráficas\n"
        "📋 `/historial` — Últimas 10 partidas\n"
        "👥 `/jugadores` — Jugadores registrados",
        parse_mode="Markdown"
    )

async def cmd_nueva(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    args = " ".join(ctx.args) if ctx.args else ""
    if args:
        resultado = parsear_partida(args)
        if resultado:
            j1, p1, j2, p2 = resultado
            ganador = guardar_partida(update.effective_chat.id, j1, p1, j2, p2)
            emoji = "🏆" if ganador != "Empate" else "🤝"
            await update.message.reply_text(
                f"✅ *Partida guardada*\n\n👤 {j1}: *{p1}*\n👤 {j2}: *{p2}*\n\n{emoji} Ganador: *{ganador}*",
                parse_mode="Markdown"
            )
        else:
            await update.message.reply_text("❌ Usa: `/nueva Rommer 2 Buyon 3`", parse_mode="Markdown")
        return ConversationHandler.END
    await update.message.reply_text(
        "📝 Escribe la partida:\n`Jugador1 puntos Jugador2 puntos`\nEjemplo: `Rommer 2 Buyon 3`\n\n/cancelar para salir.",
        parse_mode="Markdown"
    )
    return ESPERANDO_PARTIDA

async def recibir_partida(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    resultado = parsear_partida(update.message.text)
    if not resultado:
        await update.message.reply_text("❌ Intenta: `Rommer 2 Buyon 3`\nO /cancelar.", parse_mode="Markdown")
        return ESPERANDO_PARTIDA
    j1, p1, j2, p2 = resultado
    ganador = guardar_partida(update.effective_chat.id, j1, p1, j2, p2)
    emoji = "🏆" if ganador != "Empate" else "🤝"
    await update.message.reply_text(
        f"✅ *Partida guardada*\n\n👤 {j1}: *{p1}*\n👤 {j2}: *{p2}*\n\n{emoji} Ganador: *{ganador}*",
        parse_mode="Markdown"
    )
    return ConversationHandler.END

async def cmd_cancelar(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("❌ Cancelado.")
    return ConversationHandler.END

async def cmd_stats(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    teclado = [
        [InlineKeyboardButton("📅 Hoy",    callback_data="stats_dia"),
         InlineKeyboardButton("📆 Semana", callback_data="stats_semana")],
        [InlineKeyboardButton("🗓 Mes",    callback_data="stats_mes"),
         InlineKeyboardButton("📊 Año",    callback_data="stats_año")]
    ]
    await update.message.reply_text("📊 *¿Qué período quieres ver?*",
        reply_markup=InlineKeyboardMarkup(teclado), parse_mode="Markdown")

async def callback_stats(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    periodo = query.data.replace("stats_", "")
    await query.message.reply_text("⏳ Generando gráfica...")
    buf = generar_grafica(update.effective_chat.id, periodo)
    if buf is None:
        nombres = {"dia":"hoy","semana":"esta semana","mes":"este mes","año":"este año"}
        await query.message.reply_text(f"📭 No hay partidas {nombres.get(periodo,'')}.")
        return
    etiquetas = {"dia":"Hoy","semana":"Última semana","mes":"Este mes","año":f"Año {datetime.now().year}"}
    await query.message.reply_photo(photo=buf,
        caption=f"📊 *Estadísticas — {etiquetas.get(periodo, periodo)}*", parse_mode="Markdown")

async def cmd_historial(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    partidas = get_partidas(update.effective_chat.id, datetime.now() - timedelta(days=365))
    if not partidas:
        await update.message.reply_text("📭 No hay partidas aún."); return
    lineas = ["📋 *Últimas partidas:*\n"]
    for fecha, j1, p1, j2, p2, ganador in partidas[-10:][::-1]:
        emoji = "🏆" if ganador != "Empate" else "🤝"
        lineas.append(f"{emoji} `{fecha.strftime('%d/%m %H:%M')}` {j1} *{p1}* — {j2} *{p2}*")
    await update.message.reply_text("\n".join(lineas), parse_mode="Markdown")

async def cmd_jugadores(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    jugadores = get_todos_jugadores(update.effective_chat.id)
    if not jugadores:
        await update.message.reply_text("📭 No hay jugadores aún."); return
    lineas = ["👥 *Jugadores:*\n"] + [f"• {j}" for j in sorted(jugadores)]
    await update.message.reply_text("\n".join(lineas), parse_mode="Markdown")

# ─── MAIN ──────────────────────────────────────────────────────────────────────
def main():
    init_db()
    app = ApplicationBuilder().token(TOKEN).build()
    conv = ConversationHandler(
        entry_points=[CommandHandler("nueva", cmd_nueva)],
        states={ESPERANDO_PARTIDA: [MessageHandler(filters.TEXT & ~filters.COMMAND, recibir_partida)]},
        fallbacks=[CommandHandler("cancelar", cmd_cancelar)],
    )
    app.add_handler(CommandHandler("start",     cmd_start))
    app.add_handler(CommandHandler("help",      cmd_start))
    app.add_handler(conv)
    app.add_handler(CommandHandler("stats",     cmd_stats))
    app.add_handler(CommandHandler("historial", cmd_historial))
    app.add_handler(CommandHandler("jugadores", cmd_jugadores))
    app.add_handler(CallbackQueryHandler(callback_stats, pattern="^stats_"))
    print("🎲 Bot de Damas iniciado...")
    app.run_polling()

if __name__ == "__main__":
    main()
