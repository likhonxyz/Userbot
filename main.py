# -*- coding: utf-8 -*-
import asyncio
from threading import Event
from telethon import TelegramClient, events
from telethon.sessions import StringSession
from telethon.errors import FloodWaitError

# -----------------------------
# Hardcoded credentials (আপনার দেওয়া ভ্যালু)
# -----------------------------
API_ID = 23158619
API_HASH = "b6be1b22414a6bed8b46daa06b3492ff"
SESSION_STRING = "1BVtsOJ0Bu5vZOifHkc3J3-s3SOVYzQon4ne2MlvdwRTs-zbpq-MHiBIJPI2zj94h0vps8qQsE291wCVzZ4NnRSq0QwpzlyDHlt6SXUOee94ddvWL1k5ic4E-AK9UTQacxiJEZQ8geF9JREuIcEri3I93ET3USR3Zx5QhWfJscMGo4OidGA3SmCvgF3YkyYXoMekezCPaR-PSxCtPnTTOyXWzJSYx__5MRfyKcP9L-ih24wGJEJ87Ukmygzx7KBzA5pxCwfLWNZUojXwSYHCuJK7zoULPLECsy_hxyPURXfYFz9Zvfh6niuHCDuB6uM-98pyJPGqcDz-N_Wt75ei-qnBXiSWiEzM="
ADMIN_ID = 6360302089
GROUP_IDS = [-1002733528503]  # একাধিক হলে কমা দিয়ে দিন: [-1001, -1002, ...]

# -----------------------------
# Telethon client
# -----------------------------
client = TelegramClient(StringSession(SESSION_STRING), API_ID, API_HASH)

# -----------------------------
# Global state
# -----------------------------
is_sending = Event()
current_message = ""
send_interval = 300  # ডিফল্ট 5 মিনিট
send_task: asyncio.Task | None = None  # একটাই লুপ চালাতে দেব

# -----------------------------
# Helpers
# -----------------------------
async def start_sending_loop():
    global send_task
    if send_task and not send_task.done():
        return
    send_task = asyncio.create_task(continuous_send())

async def stop_sending_loop():
    global send_task
    is_sending.clear()
    if send_task and not send_task.done():
        send_task.cancel()
        try:
            await send_task
        except asyncio.CancelledError:
            pass
    send_task = None

# -----------------------------
# Commands
# -----------------------------
@client.on(events.NewMessage(pattern=r'^/start$'))
async def handle_start(event):
    if event.sender_id != ADMIN_ID:
        return
    await event.reply(
        "🎛 ইউজারবট কমান্ড:\n"
        "/sendall <মেসেজ> - সব গ্রুপে পাঠান\n"
        "/stop - বার্তা পাঠানো বন্ধ করুন\n"
        "/setinterval <সেকেন্ড> - ইন্টারভাল সেট করুন (ন্যূনতম 60)\n"
        "/status - বট স্ট্যাটাস চেক করুন\n"
    )

@client.on(events.NewMessage(pattern=r'^/sendall'))
async def handle_send_all(event):
    global current_message
    if event.sender_id != ADMIN_ID:
        return

    message = event.raw_text[len("/sendall"):].strip()
    if not message:
        await event.reply("⚡ ব্যবহার: `/sendall <মেসেজ>`", parse_mode="md")
        return

    current_message = message
    is_sending.set()
    await start_sending_loop()
    await event.reply(
        f"🔃 বার্তা পাঠানো শুরু হয়েছে!\nইন্টারভাল: {send_interval} সেকেন্ড\n`/stop` দিয়ে বন্ধ করুন",
        parse_mode="md",
    )

@client.on(events.NewMessage(pattern=r'^/stop$'))
async def handle_stop(event):
    if event.sender_id != ADMIN_ID:
        return
    await stop_sending_loop()
    await event.reply("⛔ বার্তা পাঠানো বন্ধ করা হয়েছে")

@client.on(events.NewMessage(pattern=r'^/setinterval'))
async def handle_set_interval(event):
    global send_interval
    if event.sender_id != ADMIN_ID:
        return
    parts = event.raw_text.split()
    if len(parts) < 2:
        await event.reply("⚡ ব্যবহার: `/setinterval <সেকেন্ড>`", parse_mode="md")
        return
    try:
        interval = int(parts[1])
        if interval < 60:
            await event.reply("⚠️ ইন্টারভাল কমপক্ষে 60 সেকেন্ড হতে হবে")
            return
        send_interval = interval
        await event.reply(f"🔄 ইন্টারভাল সেট করা হয়েছে: {send_interval} সেকেন্ড")
    except ValueError:
        await event.reply("⚠️ সেকেন্ড অবশ্যই integer হতে হবে")

@client.on(events.NewMessage(pattern=r'^/status$'))
async def handle_status(event):
    if event.sender_id != ADMIN_ID:
        return
    status = "চালু ✅" if is_sending.is_set() else "বন্ধ ❌"
    preview = (current_message[:50] + "...") if current_message else "N/A"
    await event.reply(
        "📊 বট স্ট্যাটাস:\n"
        f"অবস্থা: {status}\n"
        f"ইন্টারভাল: {send_interval} সেকেন্ড\n"
        f"গ্রুপ সংখ্যা: {len(GROUP_IDS)}\n"
        f"সর্বশেষ বার্তা: {preview}"
    )

# -----------------------------
# Sending loop
# -----------------------------
async def continuous_send():
    print("▶️ Sending loop started")
    try:
        while is_sending.is_set():
            success_count = 0
            for gid in GROUP_IDS:
                if not is_sending.is_set():
                    break
                try:
                    await client.send_message(gid, current_message)
                    print(f"✅ মেসেজ পাঠানো হয়েছে → {gid}")
                    success_count += 1
                except FloodWaitError as e:
                    wait_s = max(1, int(getattr(e, "seconds", 5)))
                    print(f"⏳ FloodWaitError for {gid}: {wait_s}s অপেক্ষা...")
                    await asyncio.sleep(wait_s)
                except Exception as e:
                    print(f"❌ গ্রুপ {gid} তে ত্রুটি: {e}")

            print(f"📊 {success_count}/{len(GROUP_IDS)} গ্রুপে সফলভাবে পাঠানো হয়েছে")

            for _ in range(send_interval):
                if not is_sending.is_set():
                    break
                await asyncio.sleep(1)
    finally:
        print("⛔ Sending loop stopped")

# -----------------------------
# Entrypoint
# -----------------------------
async def main():
    await client.start()
    print("🔹 ইউজারবট সক্রিয় হয়েছে...")
    await client.run_until_disconnected()

if __name__ == '__main__':
    try:
        client.loop.run_until_complete(main())
    except KeyboardInterrupt:
        pass
