import os
import logging
from dotenv import load_dotenv
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes
from telegram.error import BadRequest

from db import (
    check_user, get_user, get_panels, add_panel, delete_panel, get_numbers_by_panel,
    get_channels, add_channel, remove_channel, get_total_users, get_panel_stats
)

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
SUPREME_ADMIN_ID = int(os.getenv("SUPREME_ADMIN_ID", "0"))

logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)

# Input states
WAITING_FOR_CHANNEL_ID = 1
WAITING_FOR_PANEL_NAME = 2
WAITING_FOR_BROADCAST_MSG = 3

async def is_bot_admin(context: ContextTypes.DEFAULT_TYPE, channel_id: str) -> bool:
    try:
        member = await context.bot.get_chat_member(chat_id=channel_id, user_id=context.bot.id)
        return member.status in ['administrator', 'creator']
    except Exception:
        return False

async def check_force_join(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    user_id = update.effective_user.id
    channels = await get_channels()
    if not channels:
        return True

    not_joined = []
    for ch in channels:
        try:
            member = await context.bot.get_chat_member(chat_id=ch['channel_id'], user_id=user_id)
            if member.status in ['left', 'kicked']:
                not_joined.append(ch)
        except BadRequest as e:
            if "Chat not found" in str(e):
                 continue
            not_joined.append(ch)
        except Exception:
            not_joined.append(ch)

    if not_joined:
        buttons = [[InlineKeyboardButton(f"Join Channel {i+1}", url=ch['channel_url'])] for i, ch in enumerate(not_joined)]
        buttons.append([InlineKeyboardButton("✅ I have joined", callback_data="check_join")])
        reply_markup = InlineKeyboardMarkup(buttons)
        text = "🚨 **Force Join Requirement**\n\nYou must join our official channels to use this bot!"
        
        if update.message:
            await update.message.reply_text(text, reply_markup=reply_markup, parse_mode="Markdown")
        elif update.callback_query:
            await update.callback_query.message.edit_text(text, reply_markup=reply_markup, parse_mode="Markdown")
        return False
    return True

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    
    # 1. Add/Check User
    await check_user(user.id, user.username or user.first_name)

    # 2. Check Force Join
    if not await check_force_join(update, context):
        return

    # User Context
    user_data = await get_user(user.id)
    refer_balance = user_data['refer_balance'] if user_data else 0
    clones = user_data['clone_bots'] if user_data else 0

    keyboard = [
        [InlineKeyboardButton("📱 View Numbers", callback_data="numbersMenu")],
        [InlineKeyboardButton("🔗 Refer & Earn", callback_data="refer"), InlineKeyboardButton("💰 Balance", callback_data="balance")],
        [InlineKeyboardButton("📊 My Analytics", callback_data="user_analytics"), InlineKeyboardButton("🤖 Clone Bot", callback_data="cloneBot")],
        [InlineKeyboardButton("🎧 Support", callback_data="support"), InlineKeyboardButton("💸 Direct Transfer", callback_data="direct_transfer")]
    ]

    if user.id == SUPREME_ADMIN_ID:
        keyboard.append([InlineKeyboardButton("⚙️ Supreme Admin Panel", callback_data="adminPanel")])

    reply_markup = InlineKeyboardMarkup(keyboard)
    welcome_text = f"Welcome {user.first_name}!\n\nYour Stats:\nRefer Balance: {refer_balance}\nClone Bots: {clones}\n\nSelect an option below:"
    
    if update.message:
        await update.message.reply_text(welcome_text, reply_markup=reply_markup)
    elif update.callback_query:
        await update.callback_query.message.edit_text(welcome_text, reply_markup=reply_markup)

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    user_id = update.effective_user.id
    await query.answer()
    data = query.data

    if data == "check_join":
        await start(update, context)

    # ------------------ ADMIN SECTION ------------------
    elif data == "adminPanel" and user_id == SUPREME_ADMIN_ID:
        keyboard = [
            [InlineKeyboardButton("📢 Manage Force Join", callback_data="admin_channels")],
            [InlineKeyboardButton("🗂 Manage Panels", callback_data="admin_panels")],
            [InlineKeyboardButton("🤖 Clone Bots", callback_data="admin_clones"), InlineKeyboardButton("📈 Statistics", callback_data="admin_stats")],
            [InlineKeyboardButton("📡 Broadcast", callback_data="admin_broadcast"), InlineKeyboardButton("🎁 Promo Code", callback_data="admin_promo")],
            [InlineKeyboardButton("⬅️ Back to Main", callback_data="back_home")]
        ]
        await query.message.edit_text("⚙️ **Supreme Admin Panel**\nChoose an action:", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

    elif data == "admin_channels" and user_id == SUPREME_ADMIN_ID:
        channels = await get_channels()
        keyboard = []
        for ch in channels:
            keyboard.append([InlineKeyboardButton(f"❌ Remove {ch['channel_id']}", callback_data=f"del_ch_{ch['channel_id']}")])
        keyboard.append([InlineKeyboardButton("➕ Add Channel", callback_data="add_channel")])
        keyboard.append([InlineKeyboardButton("⬅️ Back", callback_data="adminPanel")])
        await query.message.edit_text("📢 **Manage Channels:**", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

    elif data == "add_channel" and user_id == SUPREME_ADMIN_ID:
        context.user_data['state'] = WAITING_FOR_CHANNEL_ID
        text = ("Send me the channel ID and URL separated by space.\n"
                "Example: `-100123456789 https://t.me/channel`\n\n"
                "⚠️ **Important**: Stop! Make sure I am an admin in that channel before sending me the details.")
        await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Cancel", callback_data="admin_channels")]]), parse_mode="Markdown")

    elif data.startswith("del_ch_") and user_id == SUPREME_ADMIN_ID:
        ch_id = int(data.split("_")[2])
        await remove_channel(ch_id)
        await query.message.edit_text("Channel removed.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Back", callback_data="admin_channels")]]))

    elif data == "admin_panels" and user_id == SUPREME_ADMIN_ID:
        panels = await get_panels()
        keyboard = []
        for p in panels:
            keyboard.append([InlineKeyboardButton(f"📁 {p['name']}", callback_data=f"apanel_{p['id']}")])
        keyboard.append([InlineKeyboardButton("➕ Add Panel", callback_data="add_panel")])
        keyboard.append([InlineKeyboardButton("⬅️ Back", callback_data="adminPanel")])
        await query.message.edit_text("🗂 **Manage Panels:**", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

    elif data == "add_panel" and user_id == SUPREME_ADMIN_ID:
        context.user_data['state'] = WAITING_FOR_PANEL_NAME
        await query.message.edit_text("Send me the new panel name.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Cancel", callback_data="admin_panels")]]))

    elif data.startswith("apanel_") and user_id == SUPREME_ADMIN_ID:
        panel_id = int(data.split("_")[1])
        total, online, offline = await get_panel_stats(panel_id)
        keyboard = [
            [InlineKeyboardButton("📱 View Numbers in this Panel", callback_data=f"panel_{panel_id}")],
            [InlineKeyboardButton("❌ Delete Panel", callback_data=f"del_panel_{panel_id}")],
            [InlineKeyboardButton("⬅️ Back", callback_data="admin_panels")]
        ]
        text = f"📊 **Panel Stats:**\nTotal Numbers: {total}\nOnline: {online}\nOffline: {offline}"
        await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

    elif data.startswith("del_panel_") and user_id == SUPREME_ADMIN_ID:
        panel_id = int(data.split("_")[2])
        await delete_panel(panel_id)
        await query.message.edit_text("Panel and its numbers deleted.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Back", callback_data="admin_panels")]]))

    elif data == "admin_stats" and user_id == SUPREME_ADMIN_ID:
        total_users = await get_total_users()
        await query.message.edit_text(f"📈 **Total Users:** {total_users}\nMore stats coming soon...", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Back", callback_data="adminPanel")]]), parse_mode="Markdown")

    elif data == "admin_broadcast" and user_id == SUPREME_ADMIN_ID:
        context.user_data['state'] = WAITING_FOR_BROADCAST_MSG
        await query.message.edit_text("📡 Please send me the broadcast message.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Cancel", callback_data="adminPanel")]]))

    # ------------------ USER SECTION ------------------
    elif data == "numbersMenu":
        panels = await get_panels()
        buttons = []
        # Pagination can be added here
        for p in panels:
            buttons.append([InlineKeyboardButton(f"📁 {p['name']}", callback_data=f"panel_{p['id']}")])
        buttons.append([InlineKeyboardButton("⬅️ Back", callback_data="back_home")])
        await query.message.edit_text("📱 **Select a Panel:**", reply_markup=InlineKeyboardMarkup(buttons), parse_mode="Markdown")
        
    elif data.startswith("panel_"):
        panel_id = int(data.split("_")[1])
        numbers = await get_numbers_by_panel(panel_id)
        buttons = []
        for n in numbers:
             status_icon = "🟢" if n['status'] == 'online' else "🔴"
             buttons.append([InlineKeyboardButton(f"{status_icon} {n['phone_number']}", callback_data=f"num_{n['id']}")])
        
        buttons.append([InlineKeyboardButton("⬅️ Back to Panels", callback_data="numbersMenu")])
        
        text = "📱 **Numbers in Panel:**" if numbers else "No numbers in this panel right now."
        await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(buttons), parse_mode="Markdown")
        
    elif data.startswith("num_"):
        num_id = int(data.split("_")[1])
        keyboard = [
            [InlineKeyboardButton("📥 Receive SMS", callback_data=f"recv_{num_id}"), InlineKeyboardButton("📤 Send SMS", callback_data=f"send_{num_id}")],
            [InlineKeyboardButton("⬅️ Back", callback_data="numbersMenu")]
        ]
        await query.message.edit_text(f"Options for Number ID {num_id}:", reply_markup=InlineKeyboardMarkup(keyboard))
        
    elif data == "back_home":
        await start(update, context)
        
    else:
        # Placeholder for other buttons (cloneBot, refer, balance, etc)
        await query.message.edit_text(f"🚧 Under construction: {data}", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Back", callback_data="back_home")]]))

async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id
    state = context.user_data.get('state')
    
    if user_id != SUPREME_ADMIN_ID:
        return

    text = update.message.text
    
    if state == WAITING_FOR_CHANNEL_ID:
        try:
            parts = text.split(" ")
            if len(parts) < 2:
                raise ValueError("Incomplete info.")
            channel_id = int(parts[0])
            url = parts[1]
            
            # Check if bot is admin
            is_admin = await is_bot_admin(context, str(channel_id))
            if not is_admin:
                err = "❌ I am not an admin in that channel.\n\nPlease make me an admin first and then try adding the channel again."
                await update.message.reply_text(err, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Back", callback_data="admin_channels")]]))
                context.user_data['state'] = None
                return
            
            await add_channel(channel_id, url)
            await update.message.reply_text("✅ Channel added successfully for Force Join!", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Back", callback_data="admin_channels")]]))
            context.user_data['state'] = None
        except Exception:
            await update.message.reply_text("Invalid format. Please use: `CHANNEL_ID URL`", parse_mode="Markdown")
            
    elif state == WAITING_FOR_PANEL_NAME:
        await add_panel(text)
        await update.message.reply_text(f"✅ Panel '{text}' added!", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Back", callback_data="admin_panels")]]))
        context.user_data['state'] = None
        
    elif state == WAITING_FOR_BROADCAST_MSG:
        # Placeholder for broadcasting logic
        # In a real scenario, you'd loop through users asynchronously
        await update.message.reply_text(f"✅ Broadcast initiated (under construction).\nMessage: {text}", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Back to Admin Panel", callback_data="adminPanel")]]))
        context.user_data['state'] = None

def main() -> None:
    application = Application.builder().token(BOT_TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CallbackQueryHandler(button_handler))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, message_handler))
    
    logging.info("Starting Telegram Bot...")
    application.run_polling()

if __name__ == '__main__':
    main()
