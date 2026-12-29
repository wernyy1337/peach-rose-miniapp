"""
Бот «для тебя 🌸» — отправляет сообщение с кнопкой «открыть»,
которая запускает мини-апп с персиковой розой.

Запуск:
  1. pip install -r requirements.txt
  2. задай переменные окружения BOT_TOKEN и APP_URL (или впиши ниже)
  3. python bot.py
"""

import asyncio
import os
import logging
import signal

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update, WebAppInfo
from telegram.ext import Application, CommandHandler, ContextTypes

def _load_env() -> None:
    """Подхватить BOT_TOKEN и APP_URL из файла .env рядом с bot.py."""
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if not os.path.exists(env_path):
        return
    with open(env_path, encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def _setup_proxy() -> None:
    """На Windows httpx не видит системный прокси — переносим его из реестра в переменные окружения."""
    if os.name != "nt" or os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy"):
        return
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Internet Settings",
        ) as key:
            if not winreg.QueryValueEx(key, "ProxyEnable")[0]:
                return
            server = str(winreg.QueryValueEx(key, "ProxyServer")[0]).strip()
        if not server:
            return
        if "=" in server:  # формат «http=host:port;https=host:port»
            parts = dict(item.split("=", 1) for item in server.split(";") if "=" in item)
            server = parts.get("https") or parts.get("http") or ""
        if server:
            url = server if "://" in server else f"http://{server}"
            os.environ["HTTP_PROXY"] = url
            os.environ["HTTPS_PROXY"] = url
            os.environ.setdefault("NO_PROXY", "127.0.0.1,localhost")
    except Exception:
        pass


_load_env()
_setup_proxy()

BOT_TOKEN = os.environ.get("BOT_TOKEN", "ВСТАВЬ_ТОКЕН_ОТ_BOTFATHER")
APP_URL = os.environ.get("APP_URL", "https://ТВОЙ-ДОМЕН/index.html")  # HTTPS обязателен
# BOT_RUN_SECONDS > 0 — режим для GitHub Actions: бот работает заданное число секунд
# и мягко останавливается, чтобы не упереться в 6-часовой лимит job'а (0 — бессрочно, как раньше)
BOT_RUN_SECONDS = int(os.environ.get("BOT_RUN_SECONDS", "0") or "0")

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)  # не светить токен бота в URL запросов


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """«для тебя 🌸» + кнопка «открыть» → мини-апп."""
    keyboard = InlineKeyboardMarkup(
        [[InlineKeyboardButton("открыть", web_app=WebAppInfo(url=APP_URL))]]
    )
    await update.message.reply_text("для тебя 🌸", reply_markup=keyboard)


async def _run_limited(app: Application, seconds: int) -> None:
    """Long polling с автоматической мягкой остановкой через `seconds` секунд."""
    log = logging.getLogger(__name__)
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop.set)
        except (NotImplementedError, RuntimeError):
            pass
    await app.initialize()
    await app.start()
    await app.updater.start_polling(allowed_updates=Update.ALL_TYPES)
    log.info("Bot polling started; will stop gracefully after %s s", seconds)
    try:
        await asyncio.wait_for(stop.wait(), timeout=seconds)
    except asyncio.TimeoutError:
        pass
    finally:
        log.info("Stopping bot gracefully...")
        await app.updater.stop()
        await app.stop()
        await app.shutdown()
        log.info("Bot stopped.")


def main() -> None:
    if "ВСТАВЬ" in BOT_TOKEN or "ТВОЙ-ДОМЕН" in APP_URL:
        raise SystemExit(
            "Сначала задай BOT_TOKEN и APP_URL (переменные окружения или прямо в коде)."
        )
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler(["start", "rose"], start))
    if BOT_RUN_SECONDS > 0:
        asyncio.run(_run_limited(app, BOT_RUN_SECONDS))
    else:
        app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()