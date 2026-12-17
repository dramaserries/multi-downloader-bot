import asyncio
import glob
import os
import threading
import time
from flask import Flask
import imageio_ffmpeg
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler, filters
import yt_dlp

# FFmpeg Setup
os.environ["PATH"] += (
    os.pathsep + os.path.dirname(imageio_ffmpeg.get_ffmpeg_exe())
)

# Yahan apna naya token dalein
TOKEN = "9103593916:AAF17jAxQMOBBPd3pI5EIizS-yIM1Ow-R-w"

# /start ke saath bhejne wali image file (GitHub repo mein nishu4.jpg rakhein)
START_IMAGE = "nishu4.jpg"

app = Flask(__name__)


@app.route("/")
def home():
  return "NishuAI Bot is alive!"


def run_flask():
  app.run(
      host="0.0.0.0", port=int(os.environ.get("PORT", 8080)), use_reloader=False
  )


WELCOME_CAPTION = (
    "✦ 𝗡𝗜𝗦𝗛𝗨 𝗥𝗘𝗘𝗟 𝗦𝗧𝗨𝗗𝗜𝗢\n"
    "Your personal HD Reel & Audio studio.\n\n"
    "────────────────────────\n"
    "▸ Input   : Instagram Reel URL\n"
    "▸ Output  : Full HD MP4  •  MP3 Audio\n"
    "▸ Speed   : Instant Fetch\n"
    "────────────────────────\n\n"
    "Bas koi bhi Instagram Reel ka link bhejein aur neeche se format chunein"
    " ⚡️"
)


def cleanup_temp_files(prefix: str):
  for path in glob.glob(f"{prefix}*"):
    try:
      if os.path.isfile(path):
        os.remove(path)
    except Exception:
      pass


# ==========================================
# START COMMAND (WITH IMAGE BACKGROUND)
# ==========================================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
  keyboard = InlineKeyboardMarkup([
      [
          InlineKeyboardButton("🎬 HD Video Guide", callback_data="guide_hd"),
          InlineKeyboardButton("🎵 MP3 Audio", callback_data="guide_mp3"),
      ],
      [
          InlineKeyboardButton("ℹ️ How It Works", callback_data="how_it_works"),
      ],
  ])

  if os.path.exists(START_IMAGE):
    with open(START_IMAGE, "rb") as photo:
      await update.message.reply_photo(
          photo=photo,
          caption=WELCOME_CAPTION,
          reply_markup=keyboard,
          read_timeout=120,
          write_timeout=120,
          connect_timeout=60,
      )
  else:
    await update.message.reply_text(
        text=WELCOME_CAPTION,
        reply_markup=keyboard,
    )


# ==========================================
# LINK RECEIVED
# ==========================================
async def link_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
  url = (update.message.text or "").strip()

  # Sirf Instagram link allow karein
  if "instagram.com" not in url:
    await update.message.reply_text("⚠️ Sirf Instagram Reel ka link bhejein.")
    return

  context.user_data["url"] = url

  keyboard = [
      [
          InlineKeyboardButton("🔥 1080p (Best)", callback_data="dl_1080"),
          InlineKeyboardButton("⚡ 720p", callback_data="dl_720"),
      ],
      [
          InlineKeyboardButton("📱 360p (Small Size)", callback_data="dl_360"),
          InlineKeyboardButton("🎵 Audio (MP3)", callback_data="dl_mp3"),
      ],
  ]
  reply_markup = InlineKeyboardMarkup(keyboard)

  await update.message.reply_text(
      "◈ NISHU AI DOWNLOADER\n👇 Please select your download quality:",
      reply_markup=reply_markup,
  )


# ==========================================
# BUTTON CLICK
# ==========================================
async def button_click(update: Update, context: ContextTypes.DEFAULT_TYPE):
  query = update.callback_query
  await query.answer()

  action = query.data

  if action == "guide_hd":
    await query.message.reply_text(
        "🎬 HD Video Download\n"
        "Instagram Reel ka link bhejne ke baad 1080p, 720p, ya 360p chunein."
    )
    return
  elif action == "guide_mp3":
    await query.message.reply_text(
        "🎵 MP3 Audio Extract\n"
        "Reel link bhejne ke baad 'Audio (MP3)' button dabayein."
    )
    return
  elif action == "how_it_works":
    await query.message.reply_text(
        "ℹ️ How It Works\n"
        "1. Public Instagram Reel ka link copy karein.\n"
        "2. Yahan paste karke bhejein.\n"
        "3. Format select karein — bot download karke upload karega."
    )
    return

  url = context.user_data.get("url")
  if not url:
    await query.edit_message_text("⚠️ Link not found. Please send the link again.")
    return

  user_prefix = f"media_{query.from_user.id}_{int(time.time())}"
  cleanup_temp_files(user_prefix)

  base_opts = {
      "force_ipv4": True,
      "outtmpl": f"{user_prefix}.%(ext)s",
      "quiet": True,
      "no_warnings": True,
      "nocheckcertificate": True,
      "http_headers": {
          "User-Agent": (
              "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
              " (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
          )
      },
  }

  # Instagram ke liye cookiefile setup
  if os.path.exists("insta_cookies.txt"):
    base_opts["cookiefile"] = "insta_cookies.txt"
  elif os.path.exists("cookies.txt"):
    base_opts["cookiefile"] = "cookies.txt"

  if action == "dl_1080":
    ydl_opts = {**base_opts, "format": "best"}
    quality_text = "1080p"
  elif action == "dl_720":
    ydl_opts = {**base_opts, "format": "bestvideo[height<=720]+bestaudio/best"}
    quality_text = "720p"
  elif action == "dl_360":
    ydl_opts = {
        **base_opts,
        "format": "bestvideo[height<=360]+bestaudio/best",
        "postprocessor_args": ["-crf", "32", "-preset", "ultrafast"],
    }
    quality_text = "360p (Compressed)"
  elif action == "dl_mp3":
    ydl_opts = {
        **base_opts,
        "format": "bestaudio/best",
        "postprocessors": [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "64",
        }],
    }
    quality_text = "MP3 (64kbps)"
  else:
    return

  msg = await query.edit_message_text(
      "◈ NISHU AI • ENGINE v2.0\n"
      "╭──────────────────────\n"
      f"│ 🎬 Quality: {quality_text}\n"
      "│ ⚡ Status: Initializing...\n"
      "│ 📊 Progress: ▱▱▱▱▱▱▱▱▱▱ 0%\n"
      "╰──────────────────────\n"
      "🚀 Connecting to servers..."
  )

  last_update_time = 0
  loop = asyncio.get_running_loop()

  def progress_hook(d):
    nonlocal last_update_time
    if d["status"] == "downloading":
      current_time = time.time()
      if current_time - last_update_time >= 3:
        last_update_time = current_time

        downloaded = d.get("downloaded_bytes", 0)
        total = d.get("total_bytes") or d.get("total_bytes_estimate", 0)
        speed = d.get("_speed_str", "N/A").strip()

        if total > 0:
          percent = int((downloaded / total) * 100)
          filled = int(percent / 10)
          bar = "▰" * filled + "▱" * (10 - filled)

          text = (
              "◈ NISHU AI • ENGINE v2.0\n"
              "╭──────────────────────\n"
              f"│ 🎬 Quality: {quality_text}\n"
              f"│ 🚀 Speed: {speed}\n"
              f"│ 📊 Progress: {bar} {percent}%\n"
              "╰──────────────────────\n"
              "📥 Downloading... Please wait."
          )
          try:
            asyncio.run_coroutine_threadsafe(msg.edit_text(text), loop)
          except Exception:
            pass

  ydl_opts["progress_hooks"] = [progress_hook]
  filename = None
  info = {}

  try:
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
      info = ydl.extract_info(url, download=True)
      prepared = ydl.prepare_filename(info)
      if action == "dl_mp3":
        candidate = prepared.rsplit(".", 1)[0] + ".mp3"
        filename = candidate if os.path.exists(candidate) else prepared
      else:
        filename = prepared

    if not filename or not os.path.exists(filename):
      matches = [
          f
          for f in glob.glob(f"{user_prefix}*")
          if not f.endswith((".part", ".ytdl", ".temp"))
      ]
      if matches:
        filename = max(matches, key=os.path.getsize)

    if not filename or not os.path.exists(filename):
      raise FileNotFoundError(
          "Downloaded file ready nahi hui (output file missing)."
      )

    file_size_mb = os.path.getsize(filename) / (1024 * 1024)
    if file_size_mb > 50:
      await msg.edit_text(
          f"❌ File too large!\nSize is {file_size_mb:.1f}MB. Telegram limit is"
          " 50MB.\nPlease choose 360p or MP3."
      )
      cleanup_temp_files(user_prefix)
      return

    await msg.edit_text("⚡ Download Complete!\n📤 Uploading to Telegram...")

    if action == "dl_mp3":
      with open(filename, "rb") as audio:
        await query.message.reply_audio(
            audio=audio,
            title=info.get("title", "Audio")[:64],
            read_timeout=120,
            write_timeout=120,
            connect_timeout=60,
        )
    else:
      with open(filename, "rb") as video:
        await query.message.reply_video(
            video=video,
            caption=(
                f"✅ {quality_text} Downloaded Successfully!\n🤖 @NishuAI_Bot"
            ),
            supports_streaming=True,
            read_timeout=120,
            write_timeout=120,
            connect_timeout=60,
        )

    cleanup_temp_files(user_prefix)
    try:
      await msg.delete()
    except Exception:
      pass

  except Exception as e:
    cleanup_temp_files(user_prefix)
    error_str = str(e)[:180]
    error_msg = (
        f"❌ Process Failed:\n{error_str}\n\n"
        "(Instagram login/rate-limit, galat link, ya upload timeout ho sakta"
        " hai.)"
    )
    try:
      await msg.edit_text(error_msg)
    except Exception:
      await query.message.reply_text(error_msg)


# ==========================================
# MAIN
# ==========================================
def main():
  application = (
      Application.builder()
      .token(TOKEN)
      .read_timeout(120)
      .write_timeout(120)
      .connect_timeout(60)
      .build()
  )
  application.add_handler(CommandHandler("start", start))
  application.add_handler(
      MessageHandler(filters.TEXT & ~filters.COMMAND, link_received)
  )
  application.add_handler(CallbackQueryHandler(button_click))
  application.run_polling()


if __name__ == "__main__":
  threading.Thread(target=run_flask, daemon=True).start()
  main()
