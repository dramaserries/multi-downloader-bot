import os
import imageio_ffmpeg

# FFmpeg Setup
os.environ["PATH"] += os.pathsep + os.path.dirname(imageio_ffmpeg.get_ffmpeg_exe())

import time
import asyncio
import threading
import yt_dlp
from flask import Flask
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes, CallbackQueryHandler

# Yahan apna naya token dalein
TOKEN = "9103593916:AAF17jAxQMOBBPd3pI5EIizS-yIM1Ow-R-w"

app = Flask(__name__)

@app.route('/')
def home():
    return "NishuAI Bot is alive!"

def run_flask():
    app.run(host='0.0.0.0', port=int(os.environ.get("PORT", 8080)))

# ==========================================
# START COMMAND
# ==========================================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 <b>Welcome to Nitya's Instagram Reel Downloader!</b> ✨\n\n"
        "📸 Bas koi bhi <b>Instagram Reel</b> ka link bhejein.\n"
        "Main aapko HD Video ya MP3 Audio nikaal kar dunga. ⚡",
        parse_mode='HTML'
    )

# ==========================================
# LINK RECEIVED
# ==========================================
async def link_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    url = update.message.text
    
    # Sirf Instagram link allow karein
    if "instagram.com" not in url:
        await update.message.reply_text("⚠️ <b>Sirf Instagram Reel ka link bhejein.</b>", parse_mode='HTML')
        return

    context.user_data['url'] = url
    
    keyboard = [
        [InlineKeyboardButton("🔥 1080p (Best)", callback_data="dl_1080"),
         InlineKeyboardButton("⚡ 720p", callback_data="dl_720")],
        [InlineKeyboardButton("📱 360p (Small Size)", callback_data="dl_360"),
         InlineKeyboardButton("🎵 Audio (MP3)", callback_data="dl_mp3")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        "◈ <b>NISHU AI DOWNLOADER</b>\n👇 <b>Please select your download quality:</b>",
        reply_markup=reply_markup,
        parse_mode='HTML'
    )

# ==========================================
# BUTTON CLICK
# ==========================================
async def button_click(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    action = query.data
    url = context.user_data.get('url')
    
    if not url:
        await query.edit_message_text("⚠️ Link not found. Please send the link again.")
        return

    # Instagram ke liye cookiefile setup
    base_opts = {
        'force_ipv4': True,
        'outtmpl': 'media.%(ext)s',
        'quiet': True,
        'nocheckcertificate': True,
        'http_headers': {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        }
    }

    # Agar insta_cookies.txt hai toh use karein
    if os.path.exists('insta_cookies.txt'):
        base_opts['cookiefile'] = 'insta_cookies.txt'
    elif os.path.exists('cookies.txt'):
        base_opts['cookiefile'] = 'cookies.txt'

    if action == "dl_1080":
        ydl_opts = {**base_opts, 'format': 'best'}
        quality_text = "1080p"
    elif action == "dl_720":
        ydl_opts = {**base_opts, 'format': 'bestvideo[height<=720]+bestaudio/best'}
        quality_text = "720p"
    elif action == "dl_360":
        ydl_opts = {
            **base_opts, 
            'format': 'bestvideo[height<=360]+bestaudio/best',
            'postprocessor_args': ['-crf', '32', '-preset', 'ultrafast'],
        }
        quality_text = "360p (Compressed)"
    elif action == "dl_mp3":
        ydl_opts = {
            **base_opts,
            'format': 'bestaudio/best',
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': '64',
            }],
        }
        quality_text = "MP3 (64kbps)"
    else:
        return

    msg = await query.edit_message_text(
        f"◈ <b>NISHU AI • ENGINE v2.0</b>\n"
        f"╭──────────────────────\n"
        f"│ 🎬 <b>Quality:</b> <code>{quality_text}</code>\n"
        f"│ ⚡ Status: <code>Initializing...</code>\n"
        f"│ 📊 Progress: ▱▱▱▱▱▱▱▱▱▱ 0%\n"
        f"╰──────────────────────\n"
        f"🚀 <i>Connecting to servers...</i>",
        parse_mode='HTML'
    )

    last_update_time = 0
    loop = asyncio.get_running_loop()

    def progress_hook(d):
        nonlocal last_update_time
        if d['status'] == 'downloading':
            current_time = time.time()
            if current_time - last_update_time >= 3:
                last_update_time = current_time
                
                downloaded = d.get('downloaded_bytes', 0)
                total = d.get('total_bytes') or d.get('total_bytes_estimate', 0)
                speed = d.get('_speed_str', 'N/A').strip()
                
                if total > 0:
                    percent = int((downloaded / total) * 100)
                    filled = int(percent / 10)
                    bar = "▰" * filled + "▱" * (10 - filled)
                    
                    text = (
                        f"◈ <b>NISHU AI • ENGINE v2.0</b>\n"
                        f"╭──────────────────────\n"
                        f"│ 🎬 <b>Quality:</b> <code>{quality_text}</code>\n"
                        f"│ 🚀 Speed: <code>{speed}</code>\n"
                        f"│ 📊 Progress: {bar} {percent}%\n"
                        f"╰──────────────────────\n"
                        f"📥 <i>Downloading... Please wait.</i>"
                    )
                    try:
                        asyncio.run_coroutine_threadsafe(msg.edit_text(text, parse_mode='HTML'), loop)
                    except Exception:
                        pass

    ydl_opts['progress_hooks'] = [progress_hook]

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            filename = ydl.prepare_filename(info)
            
            if action == "dl_mp3":
                filename = filename.rsplit('.', 1)[0] + '.mp3'

        file_size_mb = os.path.getsize(filename) / (1024 * 1024)
        
        if file_size_mb > 50:
            await msg.edit_text(f"❌ File too large!\nSize is {file_size_mb:.1f}MB. Telegram limit is 50MB.\nPlease choose 360p or MP3.")
            os.remove(filename)
            return

        await msg.edit_text("⚡ Download Complete!\n📤 Uploading to Telegram...")
        
        if action == "dl_mp3":
            with open(filename, 'rb') as audio:
                await query.message.reply_audio(audio=audio, title=info.get('title', 'Audio'))
        else:
            with open(filename, 'rb') as video:
                await query.message.reply_video(video=video, caption=f"✅ {quality_text} Downloaded Successfully!\n🤖 @NishuAI_Bot")
        
        os.remove(filename)
        await msg.delete()

    except Exception as e:
        error_str = str(e)[:150].replace('_', ' ').replace('*', ' ').replace('[', ' ').replace('`', ' ').replace(']', ' ')
        error_msg = f"❌ Download Failed:\n{error_str}\n\n(Instagram block kar raha hai, ya link galat hai.)"
        await msg.edit_text(error_msg)

# ==========================================
# MAIN
# ==========================================
def main():
    application = Application.builder().token(TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, link_received))
    application.add_handler(CallbackQueryHandler(button_click))
    application.run_polling()

if __name__ == '__main__':
    threading.Thread(target=run_flask).start()
    main()
