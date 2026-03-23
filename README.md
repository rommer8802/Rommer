# 🎲 Bot de Damas — Deploy en Render (Gratis)

---

## ⚠️ Por qué PostgreSQL y no SQLite

Render en el free tier **borra el filesystem** cada vez que el servicio
se apaga (cada 15 min sin uso). Por eso usamos **PostgreSQL** — Render
te da 1 GB gratis que no se borra nunca.

---

## 📦 Archivos del proyecto

```
damas_bot/
├── bot.py           # Código del bot
├── requirements.txt # Dependencias Python
├── render.yaml      # Config automática de Render
└── README.md        # Este archivo
```

---

## 🚀 Pasos para hacer el deploy

### 1. Crea el bot en Telegram
1. Habla con [@BotFather](https://t.me/BotFather)
2. Escribe `/newbot` y sigue los pasos
3. Copia el **token** (algo como `7123456789:AAF...`)

### 2. Sube el código a GitHub
```bash
git init
git add .
git commit -m "Bot de damas"
git branch -M main
git remote add origin https://github.com/TU_USUARIO/damas-bot.git
git push -u origin main
```

### 3. Crea la cuenta en Render
- Ve a [render.com](https://render.com) y crea una cuenta gratis
- Conecta tu cuenta de GitHub

### 4. Crea el servicio con render.yaml (automático)
1. En el dashboard de Render: **New → Blueprint**
2. Selecciona tu repositorio `damas-bot`
3. Render detecta el `render.yaml` y crea automáticamente:
   - ✅ El **Worker** (bot corriendo 24/7)
   - ✅ La **base de datos PostgreSQL** gratuita
4. Antes de confirmar, agrega la variable de entorno:
   - Key: `TELEGRAM_BOT_TOKEN`
   - Value: el token de BotFather
5. Clic en **Apply** — ¡listo!

### 5. (Alternativa) Crear manualmente sin render.yaml
Si prefieres hacerlo manual:

**Base de datos:**
- New → PostgreSQL → Name: `damas-db` → Plan: Free → Create

**Worker:**
- New → Background Worker
- Conecta tu repo
- Build Command: `pip install -r requirements.txt`
- Start Command: `python bot.py`
- En Environment Variables añade:
  - `TELEGRAM_BOT_TOKEN` = tu token
  - `DATABASE_URL` = copia el "Internal Database URL" de tu PostgreSQL

---

## 💬 Comandos del bot

| Comando | Descripción |
|---------|-------------|
| `/nueva Rommer 2 Buyon 3` | Registra una partida directamente |
| `/nueva` | Registra partida paso a paso |
| `/stats` | Gráficas (hoy / semana / mes / año) |
| `/historial` | Últimas 10 partidas |
| `/jugadores` | Lista de jugadores registrados |

---

## 📊 Gráficas

Cada gráfica tiene 3 paneles:
- 🏆 Victorias por jugador
- 🎯 Puntos totales acumulados  
- ⚔️ Distribución de partidas jugadas

---

## 🔄 Actualizar el bot

Cada vez que hagas push a GitHub, Render hace el deploy automáticamente:
```bash
git add .
git commit -m "cambio"
git push
```
