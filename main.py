import asyncio
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import textwrap
from pathlib import Path

import edge_tts
import requests
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from PIL import Image, ImageDraw, ImageFont

# ---------------- CONFIG ----------------
WIDTH, HEIGHT = 1080, 1920
FPS = 30
TEMP_DIR = Path("temp")
TEMP_DIR.mkdir(exist_ok=True)

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansDevanagari-Bold.otf",
    "fonts/NotoSansDevanagari-Bold.ttf",
    "C:/Windows/Fonts/NirmalaB.ttf",
]

SLOT_CONFIG = {
    "morning": {
        "theme": "India GK & History Quiz",
        "bg": (18, 22, 34),
        "accent": (255, 196, 0),
    },
    "afternoon": {
        "theme": "Science, Space & Tech Shock Fact Quiz",
        "bg": (14, 30, 32),
        "accent": (0, 224, 176),
    },
    "evening": {
        "theme": "World Geography, Sports & Mind-Bending Riddle Quiz",
        "bg": (34, 18, 24),
        "accent": (255, 112, 67),
    },
}


def get_slot():
    hour_utc = datetime.datetime.now(datetime.timezone.utc).hour
    if hour_utc < 6:
        return "morning"
    elif hour_utc < 12:
        return "afternoon"
    return "evening"


def get_font(size):
    for path in FONT_CANDIDATES:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def send_telegram(msg: str):
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        return
    try:
        requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": msg},
            timeout=15,
        )
    except Exception as e:
        print(f"Telegram alert failed: {e}")


# ---------------- SUPABASE DEDUP ----------------
def get_used_hashes() -> set:
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_KEY")
    if not url or not key:
        return set()
    try:
        r = requests.get(
            f"{url.rstrip('/')}/rest/v1/used_questions?select=question_hash",
            headers={"apikey": key, "Authorization": f"Bearer {key}"},
            timeout=15,
        )
        if r.status_code == 200:
            return {row["question_hash"] for row in r.json()}
    except Exception as e:
        print(f"Supabase fetch warning: {e}")
    return set()


def save_used_hash(q_hash: str, question: str, video_id: str):
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_KEY")
    if not url or not key:
        return
    try:
        requests.post(
            f"{url.rstrip('/')}/rest/v1/used_questions",
            headers={
                "apikey": key,
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
            },
            json={
                "question_hash": q_hash,
                "question_text": question[:300],
                "youtube_video_id": video_id,
            },
            timeout=15,
        )
    except Exception as e:
        print(f"Supabase save warning: {e}")


# ---------------- SCRIPT GENERATOR ----------------
def generate_gk_data(slot: str, used_hashes: set) -> dict:
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise ValueError("OPENROUTER_API_KEY missing!")

    theme = SLOT_CONFIG[slot]["theme"]
    prompt = f"""
You are a viral Hindi YouTube Shorts GK script writer.
Topic: {theme}.
Create 1 unique, high-curiosity General Knowledge quiz question in natural Hindi (Devanagari script) that people watch on loop.

Return ONLY valid JSON with these exact keys:
{{
  "question": "Short Hindi question (max 14 words)",
  "options": ["Option A", "Option B", "Option C", "Option D"],
  "answer_index": 0,
  "script_intro": "Shocking 1-line hook reading the question and options quickly (no hello dosto)",
  "script_outro": "Reveal the correct answer + 1 surprising twist fact that loops smoothly back to the hook",
  "title": "Catchy Hindi+English YouTube Shorts title with #shorts #gk",
  "description": "Short description with hashtags #shorts #gk #generalknowledge #quiz #hindigk"
}}
"""
    for attempt in range(3):
        resp = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": "openrouter/free",
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.9,
            },
            timeout=45,
        )
        resp.raise_for_status()
        raw = resp.json()["choices"][0]["message"]["content"]
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if not match:
            continue
        data = json.loads(match.group(0))
        q_hash = hashlib.sha256(data["question"].strip().lower().encode()).hexdigest()
        if q_hash not in used_hashes:
            data["question_hash"] = q_hash
            return data
        print(f"Duplicate detected (attempt {attempt + 1}), retrying...")

    raise RuntimeError("Could not generate a unique GK question after 3 tries.")


# ---------------- TTS AUDIO ----------------
async def make_tts(text: str, out_path: Path):
    import asyncio
    for _v in ("hi-IN-MadhurNeural", "hi-IN-SwaraNeural", "hi-IN-MadhurNeural"):
        try:
            communicate = edge_tts.Communicate(text, voice=_v, rate="+12%")
            await communicate.save(str(out_path))
            break
        except Exception:
            await asyncio.sleep(3)
    else:
        communicate = edge_tts.Communicate(text, voice="hi-IN-MadhurNeural", rate="+12%")
        await communicate.save(str(out_path))


def get_duration(file_path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(file_path),
        ]
    ).decode().strip()
    return float(out)


# ---------------- VIDEO RENDERER ----------------
def draw_quiz_frame(data: dict, slot: str, show_answer: bool, out_path: Path):
    cfg = SLOT_CONFIG[slot]
    img = Image.new("RGB", (WIDTH, HEIGHT), cfg["bg"])
    draw = ImageDraw.Draw(img)

    # Top Badge
    badge_font = get_font(42)
    draw.rounded_rectangle([240, 140, 840, 230], radius=30, fill=cfg["accent"])
    draw.text((540, 185), "आज का महत्वपूर्ण सवाल", font=badge_font, fill=(15, 15, 15), anchor="mm")

    # Question Box
    q_font = get_font(62)
    q_lines = textwrap.wrap(data["question"], width=22)
    draw.rounded_rectangle([70, 320, 1010, 720], radius=36, fill=(255, 255, 255))
    y = 420
    for line in q_lines[:4]:
        draw.text((540, y), line, font=q_font, fill=(20, 20, 20), anchor="mm")
        y += 88

    # Options
    opt_font = get_font(48)
    labels = ["\u0915", "\u0916", "\u0917", "\u0918"]
    y_start = 840
    for i, opt in enumerate(data["options"][:4]):
        is_correct = show_answer and i == int(data["answer_index"])
        fill_color = (46, 204, 113) if is_correct else (38, 44, 60)
        text_color = (10, 10, 10) if is_correct else (255, 255, 255)
        y1 = y_start + i * 165
        draw.rounded_rectangle([90, y1, 990, y1 + 125], radius=24, fill=fill_color)
        draw.text((140, y1 + 62), f"{labels[i]}.  {opt}", font=opt_font, fill=text_color, anchor="lm")

    # Footer Hook
    foot_font = get_font(40)
    footer_text = "Sahi jawab comment karo!" if not show_answer else "Agle sawal ke liye Subscribe!"
    draw.text((540, 1680), footer_text, font=foot_font, fill=cfg["accent"], anchor="mm")

    img.save(out_path)


def render_video(data: dict, slot: str) -> Path:
    intro_mp3 = TEMP_DIR / "intro.mp3"
    outro_mp3 = TEMP_DIR / "outro.mp3"
    full_mp3 = TEMP_DIR / "full.mp3"
    img_q = TEMP_DIR / "frame_q.png"
    img_a = TEMP_DIR / "frame_a.png"
    out_mp4 = TEMP_DIR / "short.mp4"

    asyncio.run(make_tts(data["script_intro"], intro_mp3))
    asyncio.run(make_tts(data["script_outro"], outro_mp3))

    t_intro = get_duration(intro_mp3)
    t_wait = 3.0  # 3-second thinking pause with animated timer
    t_outro = get_duration(outro_mp3)
    t_question_total = t_intro + t_wait
    t_total = t_question_total + t_outro

    # Merge audio with tick-tick timer + reveal ding + suspense BGM
    tick_expr = "0.35*sin(2*PI*1000*t)*lt(mod(t,0.5),0.04)+0.15*sin(2*PI*220*t)*lt(mod(t,1.0),0.12)"
    ding_expr = "0.45*(sin(2*PI*880*t)+0.5*sin(2*PI*1320*t))*exp(-5*t)"
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", str(intro_mp3),
            "-f", "lavfi", "-t", f"{t_wait:.2f}", "-i", f"aevalsrc='{tick_expr}':s=24000",
            "-i", str(outro_mp3),
            "-f", "lavfi", "-t", "0.6", "-i", f"aevalsrc='{ding_expr}':s=24000",
            "-filter_complex", "[0:a][1:a]concat=n=2:v=0:a=1[pre];[2:a][3:a]amix=inputs=2:duration=first:dropout_transition=0[post];[pre][post]concat=n=2:v=0:a=1[a]",
            "-map", "[a]", str(full_mp3),
        ],
        check=True,
    )

    draw_quiz_frame(data, slot, show_answer=False, out_path=img_q)
    draw_quiz_frame(data, slot, show_answer=True, out_path=img_a)

    # Video with question -> answer switch + shrinking timer bar
    filter_complex = (
        f"[0:v]scale={WIDTH}:{HEIGHT},format=yuv420p[vq];"
        f"[1:v]scale={WIDTH}:{HEIGHT},format=yuv420p[va];"
        f"[vq][va]overlay=enable='gte(t,{t_question_total:.2f})'[base];"
        f"[base]drawbox=x=90:y=1545:w='900*(1-t/{t_question_total:.2f})':h=28:"
        f"color=0xFFC400:t=fill:enable='lt(t,{t_question_total:.2f})'[v]"
    )

    subprocess.run(
        [
            "ffmpeg", "-y",
            "-loop", "1", "-t", f"{t_total:.2f}", "-i", str(img_q),
            "-loop", "1", "-t", f"{t_total:.2f}", "-i", str(img_a),
            "-i", str(full_mp3),
            "-filter_complex", filter_complex,
            "-map", "[v]", "-map", "2:a",
            "-c:v", "libx264", "-r", str(FPS), "-preset", "veryfast", "-crf", "23",
            "-c:a", "aac", "-b:a", "128k",
            "-shortest", str(out_mp4),
        ],
        check=True,
    )
    return out_mp4


# ---------------- YOUTUBE UPLOADER ----------------
def upload_to_youtube(video_path: Path, data: dict) -> str:
    creds = Credentials(
        token=None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        scopes=["https://www.googleapis.com/auth/youtube.upload"],
    )
    creds.refresh(Request())
    youtube = build("youtube", "v3", credentials=creds)

    body = {
        "snippet": {
            "title": data["title"][:95],
            "description": data["description"],
            "tags": ["shorts", "gk", "generalknowledge", "hindigk", "quiz"],
            "categoryId": "27",  # Education
        },
        "status": {
            "privacyStatus": "public",
            "selfDeclaredMadeForKids": False,
        },
    }

    media = MediaFileUpload(str(video_path), chunksize=-1, resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    response = request.execute()
    return response["id"]


def cleanup():
    for f in TEMP_DIR.glob("*"):
        try:
            f.unlink()
        except Exception:
            pass


def main():
    slot = get_slot()
    print(f"Starting GK Shorts Bot for slot: {slot}")
    try:
        used_hashes = get_used_hashes()
        data = generate_gk_data(slot, used_hashes)
        video_path = render_video(data, slot)
        video_id = upload_to_youtube(video_path, data)
        save_used_hash(data["question_hash"], data["question"], video_id)
        send_telegram(f"GK Short Live ({slot})!\nTitle: {data['title']}\nhttps://youtube.com/shorts/{video_id}")
        print(f"Uploaded successfully: https://youtube.com/shorts/{video_id}")
    except Exception as e:
        err = f"GK Bot FAILED ({slot}): {e}"
        print(err)
        send_telegram(err)
        sys.exit(1)
    finally:
        cleanup()


if __name__ == "__main__":
    main()