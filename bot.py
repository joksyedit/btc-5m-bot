import os
print("Bot Start")
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
CHAT = os.getenv("TELEGRAM_CHAT_ID", "")
print("Token hai:", bool(TOKEN))
print("Chat hai:", bool(CHAT))
print("Bot OK - Green hona chahiye")
