import asyncio
import glob
import os
import subprocess
import threading
import time
from flask import Flask
import imageio_ffmpeg
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler, filters

# FFmpeg Setup
os.environ["PATH"] += (
    os.pathsep + os.path.dirname(imageio_ffmpeg.get_ffmpeg_exe())
)

# ==========================================
# TOKENS FROM ENVIRONMENT VARIABLES
# ==========================================
TOKEN = os.environ.get("BOT_TOKEN", "9103593916:AAF17jAxQMOBBPd3pI5EIizS-yIM1Ow-R-w")

START_IMAGE = "nishu4.jpg"
OVERLAY_IMAGE = "start_banner_rendered.jpg"

app = Flask(__name__)


@app.route("/")
def home():
    return "NishuAI Bot is alive!"


def run_flask():
    app.run(
        host="0.0.0.0", port=int(os.environ.get("PORT", 8080)), use_reloader=False
    )


def _load_font(size: int, bold: bool = False):
    try:
        from PIL import ImageFont

        candidates = (
            [
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
                "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
                "C:/Windows/Fonts/arialbd.ttf",
            ]
            if bold
            else [
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
                "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
                "C:/Windows/Fonts/arial.ttf",
            ]
        )
        for path in candidates:
            if os.path.exists(path):
                return ImageFont.truetype(path, size=size)
        return ImageFont.load_default()
    except Exception as e:
        print(f"[Font Error] {e}")
        return None


def build_banner_image(
    src_path: str = START_IMAGE, dst_path: str = OVERLAY_IMAGE
) -> str:
    if not os.path.exists(src_path):
        print(f"[Banner Warning] Image not found: {src_path}")
        return src_path

    try:
        from PIL import Image, ImageDraw

        base = Image.open(src_path).convert("RGBA")
        w, h = base.size

        overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        pad_x = max(20, int(w * 0.035))
        pad_y = max(20, int(h * 0.035))
        box_top = int(h * 0.48)
        box_bottom = h - pad_y

        draw.rounded_rectangle(
            [pad_x, box_top, w - pad_x, box_bottom],
            radius=max(14, int(w * 0.02)),
            fill=(8, 10, 18, 215),
            outline=(255, 212, 59, 240),
            width=max(2, int(w * 0.003)),
        )

        title_font = _load_font(max(24, int(w * 0.038)), bold=True)
        sub_font = _load_font(max(16, int(w * 0.024)), bold=True)
        body_font = _load_font(max(15, int(w * 0.022)), bold=False)

        x_left = pad_x + max(18, int(w * 0.03))
        x_right = w - pad_x - max(18, int(w * 0.03))
        max_width = max(120, x_right - x_left)
        y = box_top + max(16, int(h * 0.022))

        def draw_line(text_str, font, fill_rgba, y_pos, gap=8):
            if y_pos >= box_bottom - 14:
                return y_pos
            if font is None:
                draw.text((x_left, y_pos), text_str, fill=fill_rgba)
                return y_pos + 22

            words = text_str.split(" ")
            lines = []
            cur = ""
            for word in words:
                test = f"{cur} {word}".strip()
                bbox = draw.textbbox((0, 0), test, font=font)
                if (bbox[2] - bbox[0]) <= max_width or not cur:
                    cur = test
                else:
                    lines.append(cur)
                    cur = word
            if cur:
                lines.append(cur)

            for line in lines:
                if y_pos >= box_bottom - 14:
                    break
                for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                    draw.text(
                        (x_left + dx, y_pos + dy),
                        line,
                        font=font,
                        fill=(0, 0, 0, 245),
                    )
                draw.text((x_left, y_pos), line, font=font, fill=fill_rgba)
                bbox = draw.textbbox((0, 0), line, font=font)
                y_pos += max(18, (bbox[3] - bbox[1]) + gap)
            return y_pos

        y = draw_line(
            "NISHU REEL STUDIO", title_font, (255, 212, 59, 255), y, gap=6
        )
        y = draw_line(
            "Your personal HD Reel & Audio studio.",
            sub_font,
            (102, 227, 255, 255),
            y,
            gap=10,
        )

        if y + 10 < box_bottom - 20:
            draw.line(
                [(x_left, y), (x_right, y)],
                fill=(255, 212, 59, 140),
                width=2,
            )
            y += max(10, int(h * 0.015))

        y = draw_line(
            "Input: Instagram Reel URL",
            body_font,
            (255, 255, 255, 255),
            y,
            gap=6,
        )
        y = draw_line(
            "Output: Full HD MP4  |  MP3 Audio",
            body_font,
            (255, 255, 255, 255),
            y,
            gap=6,
        )
        y = draw_line(
            "Speed: Instant Fetch",
            body_font,
            (255, 255, 255, 255),
            y,
            gap=10,
        )
        draw_line(
            "Koi bhi Instagram Reel link bhejein aur format chunein.",
            sub_font,
            (120, 255, 175, 255),
            y,
            gap=6,
        )

        combined = Image.alpha_composite(base, overlay).convert("RGB")
        combined.save(dst_path, format="JPEG", quality=92)
        return dst_path
    except Exception as e:
        print(f"[Banner Error] {e}")
        return src_path


def cleanup_temp_files(prefix: str):
    for path in glob.glob(f"{prefix}*"):
        try:
            if os.path.isfile(path):
                os.remove(path)
        except Exception:
            pass


# ==========================================
# START COMMAND
# ==========================================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("HD Video Guide", callback_data="guide_hd"),
            InlineKeyboardButton("MP3 Audio", callback_data="guide_mp3"),
        ],
        [
            InlineKeyboardButton("How It Works", callback_data="how_it_works"),
        ],
    ])

    rendered_path = build_banner_image(START_IMAGE, OVERLAY_IMAGE)
    if os.path.exists(rendered_path):
        with open(rendered_path, "rb") as photo:
            await update.message.reply_photo(
                photo=photo,
                reply_markup=keyboard,
                read_timeout=120,
                write_timeout=120,
                connect_timeout=60,
            )
    else:
        await update.message.reply_text(
            text=(
                "NISHU REEL STUDIO\nYour personal HD Reel & Audio studio.\n\n"
                "Input: Instagram Reel URL\nOutput: Full HD MP4 | MP3 Audio\n"
                "Speed: Instant Fetch\n\nKoi bhi Instagram Reel link bhejein aur"
                " format chunein."
            ),
            reply_markup=keyboard,
        )


# ==========================================
# LINK RECEIVED
# ==========================================
async def link_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    url = (update.message.text or "").strip()

    if "instagram.com" not in url:
        await update.message.reply_text("Sirf Instagram Reel ka link bhejein.")
        return

    context.user_data["url"] = url

    keyboard = [
        [
            InlineKeyboardButton("1080p (Best)", callback_data="dl_1080"),
            InlineKeyboardButton("720p", callback_data="dl_720"),
        ],
        [
            InlineKeyboardButton("360p (Small Size)", callback_data="dl_360"),
            InlineKeyboardButton("Audio (MP3)", callback_data="dl_mp3"),
        ],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text(
        "NISHU AI DOWNLOADER\nPlease select your download quality:",
        reply_markup=reply_markup,
    )


# ==========================================
# DOWNLOAD USING AVD (SHELL KE THROUGH)
# ==========================================
def download_with_avd(url: str, output_prefix: str):
    """agent-video-downloader use karke download karta hai (shell ke through)."""

    download_dir = "./avd_download"
    os.makedirs(download_dir, exist_ok=True)

    env = os.environ.copy()
    env["AVD_DOWNLOAD_DIR"] = download_dir
    env["PATH"] = env.get("PATH", "") + ":/root/.local/bin:/usr/local/bin"

    # avd command ko shell ke through chalayein
    cmd = f"avd download '{url}'"

    print(f"[DEBUG] Running AVD: {cmd}")
    result = subprocess.run(
        cmd,
        shell=True,
        capture_output=True,
        text=True,
        timeout=180,
        env=env,
    )

    if result.returncode != 0:
        error_msg = result.stderr or result.stdout or "Unknown error"
        raise Exception(f"AVD failed: {error_msg[:200]}")

    files = glob.glob(f"{download_dir}/*")
    if not files:
        raise Exception("AVD ne koi file download nahi ki.")

    latest_file = max(files, key=os.path.getmtime)
    ext = os.path.splitext(latest_file)[1]
    output_file = f"{output_prefix}{ext}"
    os.rename(latest_file, output_file)

    return output_file


# ==========================================
# BUTTON CLICK
# ==========================================
async def button_click(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    action = query.data

    if action == "guide_hd":
        await query.message.reply_text(
            "HD Video Download\n"
            "Instagram Reel ka link bhejne ke baad 1080p, 720p, ya 360p chunein."
        )
        return
    elif action == "guide_mp3":
        await query.message.reply_text(
            "MP3 Audio Extract\n"
            "Reel link bhejne ke baad 'Audio (MP3)' button dabayein."
        )
        return
    elif action == "how_it_works":
        await query.message.reply_text(
            "How It Works\n"
            "1. Public Instagram Reel ka link copy karein.\n"
            "2. Yahan paste karke bhejein.\n"
            "3. Format select karein — bot download karke upload karega."
        )
        return

    url = context.user_data.get("url")
    if not url:
        await query.edit_message_text("Link not found. Please send the link again.")
        return

    user_prefix = f"media_{query.from_user.id}_{int(time.time())}"
    cleanup_temp_files(user_prefix)

    quality_map = {
        "dl_1080": "1080p",
        "dl_720": "720p",
        "dl_360": "360p",
        "dl_mp3": "MP3",
    }
    quality_text = quality_map.get(action, "1080p")

    msg = await query.edit_message_text(
        "NISHU AI • ENGINE v2.0\n"
        f"Quality: {quality_text}\n"
        "Status: Initializing...\n"
        "Progress: 0%"
    )

    try:
        filename = await asyncio.to_thread(
            download_with_avd, url, user_prefix
        )

        if not filename or not os.path.exists(filename):
            raise FileNotFoundError("Downloaded file missing.")

        file_size_mb = os.path.getsize(filename) / (1024 * 1024)
        if file_size_mb > 50:
            await msg.edit_text(
                f"File too large! Size is {file_size_mb:.1f}MB (limit 50MB)."
            )
            cleanup_temp_files(user_prefix)
            return

        await msg.edit_text("Download Complete! Uploading to Telegram...")

        if action == "dl_mp3":
            mp3_file = f"{user_prefix}.mp3"
            ffmpeg_cmd = [
                "ffmpeg", "-y", "-i", filename,
                "-vn", "-acodec", "libmp3lame", "-q:a", "4", mp3_file
            ]
            subprocess.run(ffmpeg_cmd, capture_output=True, timeout=60)

            if os.path.exists(mp3_file):
                with open(mp3_file, "rb") as audio:
                    await query.message.reply_audio(
                        audio=audio,
                        title="Instagram Reel Audio",
                        read_timeout=120,
                        write_timeout=120,
                        connect_timeout=60,
                    )
            else:
                with open(filename, "rb") as video:
                    await query.message.reply_video(
                        video=video,
                        caption="Audio extraction failed, sending video instead.",
                        supports_streaming=True,
                    )
        else:
            with open(filename, "rb") as video:
                await query.message.reply_video(
                    video=video,
                    caption=f"{quality_text} Downloaded Successfully!",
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
        error_msg = f"Process Failed:\n{error_str}"
        try:
            await msg.edit_text(error_msg)
        except Exception:
            await query.message.reply_text(error_msg)


# ==========================================
# ERROR HANDLER
# ==========================================
async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    print(f"[Error] {context.error}")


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
    application.add_error_handler(error_handler)
    application.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    threading.Thread(target=run_flask, daemon=True).start()
    main()sk import Flask
import imageio_ffmpeg
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler, filters

# FFmpeg Setup
os.environ["PATH"] += (
    os.pathsep + os.path.dirname(imageio_ffmpeg.get_ffmpeg_exe())
)

# Yahan apna Apify API Token dalein
APIFY_TOKEN = "apify_api_H38drW4WzMSO5AgGaBq6nUIuG5VOqf1EbPyp"# Yahan apna Telegram Token dalein
TOKEN = "9103593916:AAF17jAxQMOBBPd3pI5EIizS-yIM1Ow-R-w"

START_IMAGE = "nishu4.jpg"
OVERLAY_IMAGE = "start_banner_rendered.jpg"

app = Flask(__name__)


@app.route("/")
def home():
    return "NishuAI Bot is alive!"


def run_flask():
    app.run(
        host="0.0.0.0", port=int(os.environ.get("PORT", 8080)), use_reloader=False
    )


def _load_font(size: int, bold: bool = False):
    try:
        from PIL import ImageFont

        candidates = (
            [
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
                "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
                "C:/Windows/Fonts/arialbd.ttf",
            ]
            if bold
            else [
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
                "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
                "C:/Windows/Fonts/arial.ttf",
            ]
        )
        for path in candidates:
            if os.path.exists(path):
                return ImageFont.truetype(path, size=size)
        return ImageFont.load_default()
    except Exception as e:
        print(f"[Font Error] {e}")
        return None


def build_banner_image(
    src_path: str = START_IMAGE, dst_path: str = OVERLAY_IMAGE
) -> str:
    if not os.path.exists(src_path):
        print(f"[Banner Warning] Image not found: {src_path}")
        return src_path

    try:
        from PIL import Image, ImageDraw

        base = Image.open(src_path).convert("RGBA")
        w, h = base.size

        overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        pad_x = max(20, int(w * 0.035))
        pad_y = max(20, int(h * 0.035))
        box_top = int(h * 0.48)
        box_bottom = h - pad_y

        draw.rounded_rectangle(
            [pad_x, box_top, w - pad_x, box_bottom],
            radius=max(14, int(w * 0.02)),
            fill=(8, 10, 18, 215),
            outline=(255, 212, 59, 240),
            width=max(2, int(w * 0.003)),
        )

        title_font = _load_font(max(24, int(w * 0.038)), bold=True)
        sub_font = _load_font(max(16, int(w * 0.024)), bold=True)
        body_font = _load_font(max(15, int(w * 0.022)), bold=False)

        x_left = pad_x + max(18, int(w * 0.03))
        x_right = w - pad_x - max(18, int(w * 0.03))
        max_width = max(120, x_right - x_left)
        y = box_top + max(16, int(h * 0.022))

        def draw_line(text_str, font, fill_rgba, y_pos, gap=8):
            if y_pos >= box_bottom - 14:
                return y_pos
            if font is None:
                draw.text((x_left, y_pos), text_str, fill=fill_rgba)
                return y_pos + 22

            words = text_str.split(" ")
            lines = []
            cur = ""
            for word in words:
                test = f"{cur} {word}".strip()
                bbox = draw.textbbox((0, 0), test, font=font)
                if (bbox[2] - bbox[0]) <= max_width or not cur:
                    cur = test
                else:
                    lines.append(cur)
                    cur = word
            if cur:
                lines.append(cur)

            for line in lines:
                if y_pos >= box_bottom - 14:
                    break
                for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                    draw.text(
                        (x_left + dx, y_pos + dy),
                        line,
                        font=font,
                        fill=(0, 0, 0, 245),
                    )
                draw.text((x_left, y_pos), line, font=font, fill=fill_rgba)
                bbox = draw.textbbox((0, 0), line, font=font)
                y_pos += max(18, (bbox[3] - bbox[1]) + gap)
            return y_pos

        y = draw_line(
            "NISHU REEL STUDIO", title_font, (255, 212, 59, 255), y, gap=6
        )
        y = draw_line(
            "Your personal HD Reel & Audio studio.",
            sub_font,
            (102, 227, 255, 255),
            y,
            gap=10,
        )

        if y + 10 < box_bottom - 20:
            draw.line(
                [(x_left, y), (x_right, y)],
                fill=(255, 212, 59, 140),
                width=2,
            )
            y += max(10, int(h * 0.015))

        y = draw_line(
            "Input: Instagram Reel URL",
            body_font,
            (255, 255, 255, 255),
            y,
            gap=6,
        )
        y = draw_line(
            "Output: Full HD MP4  |  MP3 Audio",
            body_font,
            (255, 255, 255, 255),
            y,
            gap=6,
        )
        y = draw_line(
            "Speed: Instant Fetch",
            body_font,
            (255, 255, 255, 255),
            y,
            gap=10,
        )
        draw_line(
            "Koi bhi Instagram Reel link bhejein aur format chunein.",
            sub_font,
            (120, 255, 175, 255),
            y,
            gap=6,
        )

        combined = Image.alpha_composite(base, overlay).convert("RGB")
        combined.save(dst_path, format="JPEG", quality=92)
        return dst_path
    except Exception as e:
        print(f"[Banner Error] {e}")
        return src_path


def cleanup_temp_files(prefix: str):
    for path in glob.glob(f"{prefix}*"):
        try:
            if os.path.isfile(path):
                os.remove(path)
        except Exception:
            pass


# ==========================================
# START COMMAND
# ==========================================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("HD Video Guide", callback_data="guide_hd"),
            InlineKeyboardButton("MP3 Audio", callback_data="guide_mp3"),
        ],
        [
            InlineKeyboardButton("How It Works", callback_data="how_it_works"),
        ],
    ])

    rendered_path = build_banner_image(START_IMAGE, OVERLAY_IMAGE)
    if os.path.exists(rendered_path):
        with open(rendered_path, "rb") as photo:
            await update.message.reply_photo(
                photo=photo,
                reply_markup=keyboard,
                read_timeout=120,
                write_timeout=120,
                connect_timeout=60,
            )
    else:
        await update.message.reply_text(
            text=(
                "NISHU REEL STUDIO\nYour personal HD Reel & Audio studio.\n\n"
                "Input: Instagram Reel URL\nOutput: Full HD MP4 | MP3 Audio\n"
                "Speed: Instant Fetch\n\nKoi bhi Instagram Reel link bhejein aur"
                " format chunein."
            ),
            reply_markup=keyboard,
        )


# ==========================================
# LINK RECEIVED
# ==========================================
async def link_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    url = (update.message.text or "").strip()

    if "instagram.com" not in url:
        await update.message.reply_text("Sirf Instagram Reel ka link bhejein.")
        return

    context.user_data["url"] = url

    keyboard = [
        [
            InlineKeyboardButton("1080p (Best)", callback_data="dl_1080"),
            InlineKeyboardButton("720p", callback_data="dl_720"),
        ],
        [
            InlineKeyboardButton("360p (Small Size)", callback_data="dl_360"),
            InlineKeyboardButton("Audio (MP3)", callback_data="dl_mp3"),
        ],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text(
        "NISHU AI DOWNLOADER\nPlease select your download quality:",
        reply_markup=reply_markup,
    )


# ==========================================
# DOWNLOAD USING AVD (python -m avd)
# ==========================================
def download_with_avd(url: str, output_prefix: str):
    """agent-video-downloader use karke download karta hai (python -m avd)."""

    download_dir = "./avd_download"
    os.makedirs(download_dir, exist_ok=True)

    env = os.environ.copy()
    env["AVD_DOWNLOAD_DIR"] = download_dir
    env["PATH"] = env.get("PATH", "") + ":/root/.local/bin"

    # Sahi module name: python -m avd
    cmd = [sys.executable, "-m", "avd", "download", url]

    print(f"[DEBUG] Running AVD: {' '.join(cmd)}")
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=180,
        env=env,
    )

    if result.returncode != 0:
        error_msg = result.stderr or result.stdout or "Unknown error"
        raise Exception(f"AVD failed: {error_msg[:200]}")

    files = glob.glob(f"{download_dir}/*")
    if not files:
        raise Exception("AVD ne koi file download nahi ki.")

    latest_file = max(files, key=os.path.getmtime)
    ext = os.path.splitext(latest_file)[1]
    output_file = f"{output_prefix}{ext}"
    os.rename(latest_file, output_file)

    return output_file


# ==========================================
# BUTTON CLICK
# ==========================================
async def button_click(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    action = query.data

    if action == "guide_hd":
        await query.message.reply_text(
            "HD Video Download\n"
            "Instagram Reel ka link bhejne ke baad 1080p, 720p, ya 360p chunein."
        )
        return
    elif action == "guide_mp3":
        await query.message.reply_text(
            "MP3 Audio Extract\n"
            "Reel link bhejne ke baad 'Audio (MP3)' button dabayein."
        )
        return
    elif action == "how_it_works":
        await query.message.reply_text(
            "How It Works\n"
            "1. Public Instagram Reel ka link copy karein.\n"
            "2. Yahan paste karke bhejein.\n"
            "3. Format select karein — bot download karke upload karega."
        )
        return

    url = context.user_data.get("url")
    if not url:
        await query.edit_message_text("Link not found. Please send the link again.")
        return

    user_prefix = f"media_{query.from_user.id}_{int(time.time())}"
    cleanup_temp_files(user_prefix)

    quality_map = {
        "dl_1080": "1080p",
        "dl_720": "720p",
        "dl_360": "360p",
        "dl_mp3": "MP3",
    }
    quality_text = quality_map.get(action, "1080p")

    msg = await query.edit_message_text(
        "NISHU AI • ENGINE v2.0\n"
        f"Quality: {quality_text}\n"
        "Status: Initializing...\n"
        "Progress: 0%"
    )

    try:
        filename = await asyncio.to_thread(
            download_with_avd, url, user_prefix
        )

        if not filename or not os.path.exists(filename):
            raise FileNotFoundError("Downloaded file missing.")

        file_size_mb = os.path.getsize(filename) / (1024 * 1024)
        if file_size_mb > 50:
            await msg.edit_text(
                f"File too large! Size is {file_size_mb:.1f}MB (limit 50MB)."
            )
            cleanup_temp_files(user_prefix)
            return

        await msg.edit_text("Download Complete! Uploading to Telegram...")

        if action == "dl_mp3":
            mp3_file = f"{user_prefix}.mp3"
            ffmpeg_cmd = [
                "ffmpeg", "-y", "-i", filename,
                "-vn", "-acodec", "libmp3lame", "-q:a", "4", mp3_file
            ]
            subprocess.run(ffmpeg_cmd, capture_output=True, timeout=60)

            if os.path.exists(mp3_file):
                with open(mp3_file, "rb") as audio:
                    await query.message.reply_audio(
                        audio=audio,
                        title="Instagram Reel Audio",
                        read_timeout=120,
                        write_timeout=120,
                        connect_timeout=60,
                    )
            else:
                with open(filename, "rb") as video:
                    await query.message.reply_video(
                        video=video,
                        caption="Audio extraction failed, sending video instead.",
                        supports_streaming=True,
                    )
        else:
            with open(filename, "rb") as video:
                await query.message.reply_video(
                    video=video,
                    caption=f"{quality_text} Downloaded Successfully!",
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
        error_msg = f"Process Failed:\n{error_str}"
        try:
            await msg.edit_text(error_msg)
        except Exception:
            await query.message.reply_text(error_msg)


# ==========================================
# ERROR HANDLER
# ==========================================
async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    print(f"[Error] {context.error}")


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
    application.add_error_handler(error_handler)
    application.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    threading.Thread(target=run_flask, daemon=True).start()
    main()
