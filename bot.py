import os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CallbackQueryHandler, ContextTypes
from apscheduler.schedulers.asyncio import AsyncIOScheduler

BOT_TOKEN = os.getenv("BOT_TOKEN")
GROUP_ID = int(os.getenv("GROUP_ID"))

SGT = ZoneInfo("Asia/Singapore")
participants = {}

def get_next_monday():
    today = datetime.now(SGT)
    days_ahead = 7 - today.weekday()
    return today + timedelta(days=days_ahead)

async def send_poll(context, date, shift, max_pax):
    key = f"{date.strftime('%Y%m%d')}_{shift}"
    participants[key] = {"names": [], "max": max_pax}

    text = format_message(date, shift, key)

    button = InlineKeyboardMarkup([
        [InlineKeyboardButton("GET", callback_data=key)]
    ])

    await context.bot.send_message(
        chat_id=GROUP_ID,
        text=text,
        reply_markup=button
    )

def format_message(date, shift, key):
    data = participants[key]
    names = data["names"]
    max_pax = data["max"]

    name_list = "\n".join([f"{i+1}. {name}" for i, name in enumerate(names)])
    if not name_list:
        name_list = "No one yet"

    return f"""{date.strftime('%A %d %B %Y').upper()}
{shift} DEPLOYMENT

Max - {max_pax} Headcounts

Current:
{name_list}

Total: {len(names)}/{max_pax}"""

async def button_click(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    key = query.data
    user = query.from_user.full_name

    if key not in participants:
        await query.answer("This poll is no longer active.", show_alert=True)
        return

    names = participants[key]["names"]
    max_pax = participants[key]["max"]

    if user in names:
        names.remove(user)
    else:
        if len(names) >= max_pax:
            await query.answer("Already full.", show_alert=True)
            return
        names.append(user)

    date_str, shift = key.split("_")
    date = datetime.strptime(date_str, "%Y%m%d").replace(tzinfo=SGT)

    await query.edit_message_text(
        text=format_message(date, shift, key),
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("GET", callback_data=key)]
        ])
    )

async def release_week(context: ContextTypes.DEFAULT_TYPE):
    monday = get_next_monday()

    for i in range(7):
        date = monday + timedelta(days=i)

        # Monday to Friday day deployment
        if date.weekday() <= 4:
            await send_poll(context, date, "DAY", 4)

        # Night deployment every night
        if date.weekday() <= 3:
            await send_poll(context, date, "NIGHT", 8)
        else:
            await send_poll(context, date, "NIGHT", 5)

async def post_init(application):
    scheduler = AsyncIOScheduler(timezone=SGT)

    scheduler.add_job(
        release_week,
        "cron",
        day_of_week="wed",
        hour=23,
        minute=59,
        args=[application]
    )

    scheduler.start()

def main():
    app = Application.builder().token(BOT_TOKEN).post_init(post_init).build()
    app.add_handler(CallbackQueryHandler(button_click))
    app.run_polling()

if __name__ == "__main__":
    main()
