import asyncio
import aiohttp
import time
from datetime import datetime
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes, MessageHandler, filters, Defaults
from telegram.constants import ParseMode

# --- CONFIG ---
TOKEN = "8691556526:AAHMhoEzI4NrBXyabb5Imug4K_bRcZ5i4Sg"
ADMINS = set() # This will be populated dynamically 

is_running = False
last_issue = None
history_data = []
win_count = 0
target_win = 30 
is_no_limit = False 
next_prediction = "S"
admin_input_status = {}
worker_task = None

def to_fancy(text):
    fancy_dict = {"0":"𝟎","1":"𝟏","2":"𝟐","3":"𝟑","4":"𝟒","5":"𝟓","6":"𝟔","7":"𝟕","8":"𝟖","9":"𝟗",
                  "B":"𝐁","S":"𝐒","BIG":"𝐁𝐈𝐆","SMALL":"𝐒𝐌𝐀𝐋𝐋"}
    for k, v in fancy_dict.items(): text = text.replace(k, v)
    return text

def main_keyboard():
    # ခလုတ်တွေကို မျက်စိမရှုပ်အောင် ပြန်စီထားတယ်
    kb = [
        [KeyboardButton("🚀 START (No Limit)"), KeyboardButton("🚀 START (Target Mode)")],
        [KeyboardButton("🛑 STOP"), KeyboardButton("📂 GET BOT FILE")],
        [KeyboardButton("🏆 SET WIN 10"), KeyboardButton("🏆 SET WIN 30"), KeyboardButton("🏆 SET WIN 50")],
        [KeyboardButton("➕ ADD ADMIN ID")]
    ]
    return ReplyKeyboardMarkup(kb, resize_keyboard=True)

def predict_with_formula(last_number):
    return "B" if (last_number * 3 + 7) % 10 >= 5 else "S"

async def fetch_api():
    url = f"https://draw.ar-lottery01.com/TrxWinGo/TrxWinGo_1M/GetHistoryIssuePage.json?t={int(time.time())}"
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=20) as r:
                if r.status == 200:
                    res = await r.json(content_type=None)
                    if res and res.get("code") == 0: return res["data"]["list"]
                return None
    except: return None

async def worker(context: ContextTypes.DEFAULT_TYPE):
    global last_issue, is_running, history_data, win_count, target_win, next_prediction, is_no_limit
    while is_running:
        try:
            data = await fetch_api()
            if not data:
                await asyncio.sleep(4); continue
            curr = data[0]
            issue = str(curr.get("issueNumber"))
            if issue == last_issue:
                await asyncio.sleep(2); continue
            num = int(curr["number"])
            actual_res = "B" if num >= 5 else "S"
            status = "✅𝐖𝐈𝐍" if actual_res == next_prediction else "🔴𝐋𝐎𝐒"
            if actual_res == next_prediction: win_count += 1
            line = f"<code>{to_fancy(issue[-5:])}</code> • {to_fancy(next_prediction)}×𝟏 • {status} • {to_fancy(str(num))}"
            history_data.append(line)
            if len(history_data) > 10: history_data.pop(0)
            next_prediction = predict_with_formula(num)
            last_issue = issue 
            limit_info = "∞" if is_no_limit else to_fancy(str(target_win))
            msg = (f"✨ **TRX Wingo Prediction Update!** ✨\n\n"
                   f"⏰ Current Time: {datetime.now().strftime("%I:%M %p")}\n"
                   f"🏆 Wins: {win_count} / {limit_info} (Target)\n\n"
                   f"📊 **Recent Results:**\n{' \n'.join(history_data)}\n\n"
                   f"🔮 **Next Prediction for Issue {to_fancy(str(int(issue)+1)[-5:])}: {to_fancy('BIG' if next_prediction == 'B' else 'SMALL')}**\n"
                   f"_Stay tuned for the next exciting round!_ 🚀")
            for admin in ADMINS:
                try: await context.bot.send_message(chat_id=admin, text=msg)
                except: pass
            if not is_no_limit and win_count >= target_win:
                is_running = False
                for admin in ADMINS:
                    await context.bot.send_message(chat_id=admin, text=f"🎉 **CONGRATULATIONS!** 🎉\n🎯 **Target {target_win} Wins REACHED!**\nBot has successfully completed its mission and is now stopped. Great job! 🥳")
                break
            await asyncio.sleep(3)
        except: await asyncio.sleep(5)

async def handle_messages(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global is_running, win_count, target_win, admin_input_status, worker_task, history_data, is_no_limit
    user_id = update.effective_user.id
    if not ADMINS: ADMINS.add(user_id)
    if user_id not in ADMINS: return
    text = update.message.text

    if admin_input_status.get(user_id) == "WAIT":
        try:
            new_id = int(text); ADMINS.add(new_id); admin_input_status[user_id] = None
            await update.message.reply_text(f"🎉 **Admin Added Successfully!** 🎉\nNew Admin ID: `{new_id}` has been added. Welcome aboard! 🌟")
        except: pass
        return

    if text == "📂 GET BOT FILE":
        try:
            await context.bot.send_document(
                chat_id=update.effective_chat.id,
                document=open("bot.py", "rb"),
                caption="Here's your bot file (bot.py)! 🤖📁\n_Keep it safe and happy botting!_ ✨"
            )
        except:
            await update.message.reply_text("Oops! 😅 I couldn't find the `bot.py` file. Please make sure it's saved as `bot.py` in the correct directory! 🧐")

    elif "START" in text:
        is_no_limit = True if "No Limit" in text else False
        win_count = 0; history_data = []; is_running = True
        if worker_task: worker_task.cancel()
        worker_task = asyncio.create_task(worker(context))
        await update.message.reply_text(f"🚀 **Bot has been successfully STARTED!** 🚀\n_Get ready for some predictions!_ ✨", reply_markup=main_keyboard())
    
    elif text == "🛑 STOP":
        is_running = False
        if worker_task: worker_task.cancel()
        await update.message.reply_text("🛑 **Bot has been STOPPED!** 🛑\n_Taking a break now!_ 😴")
    
    elif "SET WIN" in text:
        target_win = int(text.split()[-1])
        await update.message.reply_text(f"🎯 **Prediction Target Set!** 🎯\nNow aiming for: `{target_win}` Wins! Let's do this! 💪")
    
    elif text == "➕ ADD ADMIN ID":
        admin_input_status[user_id] = "WAIT"
        await update.message.reply_text("🆔 **Please send the Admin ID you'd like to add.**\n_I'm waiting for the magic number!_ ✨")

if __name__ == '__main__':
    app = ApplicationBuilder().token(TOKEN).defaults(Defaults(parse_mode=ParseMode.HTML)).build()
    app.add_handler(CommandHandler("start", lambda u, c: u.message.reply_text("🕹 **Bot is READY to roll!** 🚀\n_Let's start predicting!_ ✨", reply_markup=main_keyboard()) if u.effective_user.id in ADMINS else None))
    app.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), handle_messages))
    print("V96 GHOST-ULTRA Online...")
    app.run_polling(drop_pending_updates=True)
