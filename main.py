import os
import asyncio
import logging
from starlette.applications import Starlette
from starlette.routing import Route
from starlette.requests import Request
from starlette.responses import PlainTextResponse, Response
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

# Включаем логирование, чтобы видеть, что происходит
logging.basicConfig(level=logging.INFO)

# --- Чтение переменных окружения (их мы зададим позже на сайте Render) ---
TOKEN = os.environ.get("BOT_TOKEN")
if not TOKEN:
    raise ValueError("Нет переменной окружения BOT_TOKEN")

# Render сам создает эту переменную с адресом вашего сервиса.
RENDER_URL = os.environ.get("RENDER_EXTERNAL_URL")
PORT = int(os.environ.get("PORT", 8000))  # Render требует слушать этот порт

# --- Обработчики команд бота ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Ответ на команду /start."""
    await update.message.reply_text("Привет! Я успешно запущен на Render.com 🚀")

async def main():
    """Главная функция, которая запускает бота и веб-сервер."""
    # 1. Создаем приложение бота
    bot_app = Application.builder().token(TOKEN).updater(None).build()
    bot_app.add_handler(CommandHandler("start", start))

    # 2. Устанавливаем веб-хук, чтобы Telegram знал, куда слать сообщения.
    # URL для веб-хука: наш публичный адрес + путь /webhook
    webhook_url = f"{RENDER_URL}/webhook"
    await bot_app.bot.set_webhook(url=webhook_url, allowed_updates=Update.ALL_TYPES)
    logging.info(f"Веб-хук установлен на {webhook_url}")

    # 3. Создаем Starlette-приложение (веб-сервер), которое будет слушать запросы.
    async def webhook_handler(request: Request) -> Response:
        """Эта функция вызывается, когда Telegram присылает новое сообщение."""
        json_data = await request.json()
        update = Update.de_json(json_data, bot_app.bot)
        await bot_app.update_queue.put(update)  # Передаем сообщение боту
        return Response()

    async def health_check(request: Request) -> PlainTextResponse:
        """Endpoint для проверки здоровья. Render его регулярно пингует."""
        return PlainTextResponse("OK")

    # Настраиваем маршруты веб-сервера
    starlette_app = Starlette(routes=[
        Route("/webhook", webhook_handler, methods=["POST"]),
        Route("/healthcheck", health_check, methods=["GET"]),
        Route("/", health_check, methods=["GET"]),  # Для простоты пусть корень тоже отвечает OK
    ])

    # 4. Запускаем веб-сервер.
    import uvicorn
    server = uvicorn.Server(uvicorn.Config(starlette_app, host="0.0.0.0", port=PORT, log_level="info"))

    async with bot_app:
        await bot_app.start()
        await server.serve()  # Сервер работает бесконечно
        await bot_app.stop()

if __name__ == "__main__":
    asyncio.run(main())
