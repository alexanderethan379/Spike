"""Print the chat id(s) that have messaged your bot.

1. Put TELEGRAM_BOT_TOKEN in .env
2. Open your bot in Telegram and send it any message (e.g. "hi")
3. Run: python -m spike.tools.telegram_chat_id
"""
import os
import sys

import requests
from dotenv import load_dotenv


def main() -> int:
    load_dotenv()
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        print("TELEGRAM_BOT_TOKEN is not set in .env")
        return 1
    r = requests.get(f"https://api.telegram.org/bot{token}/getUpdates", timeout=15)
    data = r.json()
    if not data.get("ok"):
        print("Telegram error:", data)
        return 1
    chats = {}
    for upd in data.get("result", []):
        msg = upd.get("message") or upd.get("channel_post") or {}
        chat = msg.get("chat") or {}
        if "id" in chat:
            chats[chat["id"]] = chat.get("username") or chat.get("title") or chat.get("first_name")
    if not chats:
        print("No messages yet. Send your bot a message in Telegram, then run this again.")
        return 1
    for cid, name in chats.items():
        print(f"TELEGRAM_CHAT_ID={cid}    ({name})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
