import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.types import Message
from aiogram.filters import Command,CommandStart
import requests 
from flask import Flask,jsonify,request
from datetime import datetime

bot = Bot(token='8912560200:AAGDsZnv0IEEnLM2-4gaz3dnyENBIULjGVg')
ADMIN_ID = 8912560200

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("bot")

app = Flask(__name__)
dp = Dispatcher()


# ---------- функция публичного IP сервера ----------
def get_my_IP(timeout: float = 5.0) -> str | None:
    services = [
        ("https://api.ipify.org?format=json", "json", "ip"),
        ("https://api64.ipify.org?format=json", "json", "ip"),
        ("https://ifconfig.me/all.json", "json", "ip_addr"),
        ("https://ipinfo.io/json", "json", "ip"),
        ("https://icanhazip.com", "text", None),
    ]
    for url, kind, key in services:
        try:
            resp = requests.get(url, timeout=timeout)
            resp.raise_for_status()
            if kind == "json":
                ip = resp.json().get(key)
                if ip:
                    return ip.strip()
            else:
                ip = resp.text.strip()
                if ip:
                    return ip
        except Exception:
            continue
    return None


# ---------- HTTP-эндпоинт ----------
@app.route("/get_my_ip", methods=["GET"])
def get_my_ip_handler():
    xff = request.headers.get("X-Forwarded-For", "")
    client_ip = xff.split(",")[0].strip() if xff else request.remote_addr
    ua = request.headers.get("User-Agent", "unknown")[:80]
    now = datetime.now().strftime("%H:%M:%S")

    server_ip = get_my_IP()

    # ---- лог в терминал VSCode ----
    log.info(
        "HTTP | ip=%s | server_ip=%s | ua=%s",
        client_ip, server_ip, ua,
    )

    # ---- уведомление в Telegram ----
    try:
        requests.post(
            f"https://api.telegram.org/bot{'8912560200:AAGDsZnv0IEEnLM2-4gaz3dnyENBIULjGVg'}/sendMessage",
            json={
                "chat_id": ADMIN_ID,
                "text": (
                    f"👀 Кто-то открыл ссылку\n"
                    f"🕒 {now}\n"
                    f"📱 IP посетителя: <code>{client_ip}</code>\n"
                    f"🖥 IP сервера: <code>{server_ip or '?'}</code>\n"
                    f"🧭 UA: <code>{ua}</code>"
                ),
                "parse_mode": "HTML",
            },
            timeout=5,
        )
    except Exception as e:
        log.warning("Не удалось отправить уведомление: %s", e)

    return jsonify({
        "ok": True,
        "ip": server_ip,
        "client_ip": client_ip,
        "time": now,
    })


# ---------- вспомогательный лог для Telegram ----------
def log_telegram_event(message: Message, event: str):
    user = message.from_user
    log.info(
        "TG   | event=%s | user_id=%s | username=@%s | ip=нет (Telegram не передаёт)",
        event,
        user.id if user else "?",
        user.username if user and user.username else "—",
    )


# ---------- команды ----------
@dp.message(Command("start"))
async def cmd_start(message: Message):
    log_telegram_event(message, "/start")
    await message.answer(
        "Привет! Команды:\n"
        "/ip — публичный IP сервера\n"
        "/web — ссылка для отслеживания IP посетителей\n\n"
        "⚠️ Telegram не передаёт IP пользователя боту. "
        "Чтобы увидеть IP человека — отправьте ему ссылку из /web."
    )


@dp.message(Command("ip"))
async def cmd_ip(message: Message):
    log_telegram_event(message, "/ip")
    await message.answer("Определяю IP...")
    ip = await asyncio.to_thread(get_my_IP)
    if ip is None:
        await message.answer("❌ Не удалось определить IP.")
        log.warning("/ip | не удалось определить публичный IP")
    else:
        await message.answer(
            f"🌐 Публичный IP сервера:\n<code>{ip}</code>",
            parse_mode="HTML",
        )
        log.info("/ip | server_ip=%s", ip)


@dp.message(Command("web"))
async def cmd_web(message: Message):
    log_telegram_event(message, "/web")
    await message.answer(
        "🔗 Ссылка для отслеживания:\n\n"
        "<b>В вашей сети:</b>\n"
        "<code>http://172.20.10.3:5000/get_my_ip</code>\n\n"
        "<b>Снаружи (через ngrok):</b>\n"
        "запустите <code>ngrok http 5000</code> и добавьте "
        "<code>/get_my_ip</code> к выданному https-адресу.\n\n"
        "IP каждого, кто откроет ссылку, появится в терминале VSCode "
        "и придёт вам в Telegram.",
        parse_mode="HTML",
    )


# ---------- запуск ----------
def run_flask():
    app.run(host="0.0.0.0", port=5000, debug=False, use_reloader=False)


async def main():
    loop = asyncio.get_running_loop()
    loop.run_in_executor(None, run_flask)
    log.info("Бот запущен, polling...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
