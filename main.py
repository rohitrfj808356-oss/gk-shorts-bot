import asyncio
import datetime
import hashlib
import json
import os
import random
import re
import shutil
import subprocess
from pathlib import Path
from urllib.parse import quote

import edge_tts
import requests
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from PIL import Image, ImageDraw, ImageFont, ImageOps

# ---------------- CONFIG ----------------
WIDTH, HEIGHT = 1080, 1920
FPS = 30
TEMP_DIR = Path("temp_gk")
TEMP_DIR.mkdir(exist_ok=True)

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "C:/Windows/Fonts/NirmalaB.ttf",
    "C:/Windows/Fonts/mangalb.ttf",
]

THEMES = {
    "navy_gold": {
        "bg": (10, 20, 48),
        "card": (18, 34, 74),
        "border": (255, 196, 0),
        "accent": (255, 215, 64),
        "text": (255, 255, 255),
        "sub": (200, 220, 255),
    },
    "crimson_white": {
        "bg": (45, 8, 16),
        "card": (72, 16, 28),
        "border": (255, 255, 255),
        "accent": (255, 214, 0),
        "text": (255, 255, 255),
        "sub": (255, 215, 215),
    },
    "emerald_yellow": {
        "bg": (6, 36, 28),
        "card": (12, 58, 44),
        "border": (255, 224, 60),
        "accent": (255, 224, 60),
        "text": (255, 255, 255),
        "sub": (195, 255, 225),
    },
    "purple_cyan": {
        "bg": (24, 12, 52),
        "card": (42, 22, 86),
        "border": (0, 229, 255),
        "accent": (0, 229, 255),
        "text": (255, 255, 255),
        "sub": (220, 205, 255),
    },
}

TOPICS_POOL = [
    "भारत की 7 सबसे लंबी नदियां",
    "दुनिया के 7 सबसे बड़े देश",
    "भारत के 7 सबसे ऊंचे पर्वत शिखर",
    "सौरमंडल के 7 प्रमुख ग्रह और उनकी खासियत",
    "भारत के 7 सबसे पहले ऐतिहासिक व्यक्तित्व",
    "दुनिया के 7 अजूबे",
    "भारत के 7 सबसे बड़े राज्य क्षेत्रफल के अनुसार",
    "भारत के 7 प्रमुख अंतरिक्ष मिशन (ISRO)",
    "दुनिया की 7 सबसे गहरी झीलें",
    "भारत के 7 प्रमुख राष्ट्रीय उद्यान",
]


def get_slot():
    hour_utc = datetime.datetime.now(datetime.timezone.utc).hour
    if hour_utc < 6:
        return "morning"
    elif hour_utc < 12:
        return "afternoon"
    return "evening"


def get_font(size: int):
    for path in FONT_CANDIDATES:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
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


def save_used_hash(q_hash: str, topic: str, video_id: str):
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
                "question": topic,
                "video_id": video_id,
            },
            timeout=15,
        )
    except Exception as e:
        print(f"Supabase save warning: {e}")


# ---------------- LISTICLE GENERATOR ----------------
def generate_listicle_data(slot: str, used_hashes: set) -> dict:
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY missing!")

    chosen_topic = random.choice(TOPICS_POOL)
    prompt = f"""
You are a viral Hindi YouTube Shorts GK script writer.
Create a FAST, ZERO-PAUSE listicle script in the style of a 3D info reel.
Topic suggestion: {chosen_topic} (or pick a fresh unique Indian/World GK Top-6 listicle topic).

Return ONLY valid JSON with this exact structure (no markdown, no backticks):
{{
  "topic": "Short catchy Hindi topic title (4-7 words)",
  "title": "Viral Hindi+English YouTube Shorts title with #shorts #gk #hindigk",
  "description": "Short Hindi description with #shorts #gk #generalknowledge #hindigk #facts",
  "intro_line": "Fast 1-sentence Hindi hook (max 10 words, no greetings)",
  "items": [
    {{
      "rank": "1",
      "name_hi": "Hindi name/label (short)",
      "fact_hi": "Crisp 1-line Hindi fact (6-10 words)",
      "image_query": "Clean English Wikimedia search query (e.g. Ganges river India, Mount Everest, Narendra Modi)"
    }}
  ],
  "outro_line": "1 short Hindi question for comments (max 10 words)"
}}
Rules:
- Exactly 6 items in "items".
- Keep Hindi natural, punchy, and factual.
- No quiz options (no A/B/C/D).
"""

    for attempt in range(3):
        r = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": "openai/gpt-4o-mini",
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.9,
            },
            timeout=45,
        )
        r.raise_for_status()
        raw = r.json()["choices"][0]["message"]["content"].strip()
        raw = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.MULTILINE).strip()
        data = json.loads(raw)
        q_hash = hashlib.sha256(data["topic"].encode("utf-8")).hexdigest()[:16]
        if q_hash not in used_hashes or attempt == 2:
            data["q_hash"] = q_hash
            return data

    raise RuntimeError("Could not generate listicle data.")


# ---------------- WIKIMEDIA REAL IMAGE FETCH ----------------
def fetch_wikimedia_image(query: str, out_path: Path) -> bool:
    try:
        search_url = (
            "https://commons.wikimedia.org/w/api.php"
            f"?action=query&generator=search&gsrsearch={quote(query)}"
            "&gsrnamespace=6&gsrlimit=5&prop=imageinfo&iiprop=url|mime"
            "&iiurlwidth=900&format=json"
        )
        headers = {"User-Agent": "GKExpressHindiBot/1.0"}
        r = requests.get(search_url, headers=headers, timeout=15)
        if r.status_code != 200:
            return False
        pages = r.json().get("query", {}).get("pages", {})
        for page in pages.values():
            infos = page.get("imageinfo", [])
            if not infos:
                continue
            mime = infos[0].get("mime", "")
            img_url = infos[0].get("thumburl") or infos[0].get("url")
            if img_url and ("jpeg" in mime or "png" in mime):
                ir = requests.get(img_url, headers=headers, timeout=20)
                if ir.status_code == 200 and len(ir.content) > 5000:
                    out_path.write_bytes(ir.content)
                    return True
    except Exception as e:
        print(f"Image fetch failed for '{query}': {e}")
    return False


# ---------------- 3D-STYLE CARD RENDER ----------------
def wrap_text(text: str, font, max_width: int, draw: ImageDraw.ImageDraw):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        test = f"{cur} {w}".strip()
        bbox = draw.textbbox((0, 0), test, font=font)
        if bbox[2] - bbox[0] <= max_width:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def create_card_frame(
    badge_text: str,
    title_text: str,
    sub_text: str,
    img_path: Path | None,
    theme: dict,
    out_path: Path,
):
    canvas = Image.new("RGB", (WIDTH, HEIGHT), theme["bg"])
    draw = ImageDraw.Draw(canvas)

    # Outer 3D border frame
    draw.rounded_rectangle(
        [45, 70, WIDTH - 45, HEIGHT - 70],
        radius=48,
        fill=theme["card"],
        outline=theme["border"],
        width=10,
    )
    # Subtle shadow inner frame
    draw.rounded_rectangle(
        [70, 95, WIDTH - 70, HEIGHT - 95],
        radius=36,
        outline=theme["accent"],
        width=3,
    )

    # Top pill badge
    badge_font = get_font(44)
    draw.rounded_rectangle(
        [180, 140, WIDTH - 180, 235],
        radius=45,
        fill=theme["accent"],
    )
    draw.text((WIDTH // 2, 187), badge_text, font=badge_font, fill=(15, 15, 15), anchor="mm")

    # Center real image frame
    box_x1, box_y1, box_x2, box_y2 = 120, 310, WIDTH - 120, 1080
    draw.rounded_rectangle(
        [box_x1 - 10, box_y1 - 10, box_x2 + 10, box_y2 + 10],
        radius=36,
        fill=theme["border"],
    )
    if img_path and img_path.exists():
        try:
            photo = Image.open(img_path).convert("RGB")
            photo = ImageOps.fit(
                photo,
                (box_x2 - box_x1, box_y2 - box_y1),
                method=Image.Resampling.LANCZOS,
            )
            canvas.paste(photo, (box_x1, box_y1))
        except Exception:
            draw.rounded_rectangle([box_x1, box_y1, box_x2, box_y2], radius=28, fill=(25, 40, 80))
    else:
        draw.rounded_rectangle([box_x1, box_y1, box_x2, box_y2], radius=28, fill=(25, 40, 80))

    # Title text
    title_font = get_font(64)
    t_lines = wrap_text(title_text, title_font, WIDTH - 180, draw)[:2]
    y = 1170
    for line in t_lines:
        draw.text((WIDTH // 2, y), line, font=title_font, fill=theme["accent"], anchor="mm")
        y += 88

    # Sub/fact text
    sub_font = get_font(48)
    s_lines = wrap_text(sub_text, sub_font, WIDTH - 180, draw)[:3]
    y += 45
    for line in s_lines:
        draw.text((WIDTH // 2, y), line, font=sub_font, fill=theme["text"], anchor="mm")
        y += 72

    # Bottom branding
    brand_font = get_font(36)
    draw.text(
        (WIDTH // 2, HEIGHT - 150),
        "GK EXPRESS HINDI",
        font=brand_font,
        fill=theme["sub"],
        anchor="mm",
    )
    canvas.save(out_path)


# ---------------- AUDIO & VIDEO ----------------
async def make_tts(text: str, voice: str, rate: str, out_path: Path):
    voices = [voice, "hi-IN-SwaraNeural" if voice == "hi-IN-MadhurNeural" else "hi-IN-MadhurNeural"]
    for attempt in range(4):
        try:
            v = voices[attempt % len(voices)]
            communicate = edge_tts.Communicate(text, voice=v, rate=rate)
            await communicate.save(str(out_path))
            return
        except Exception as e:
            print(f"TTS retry {attempt+1} failed: {e}")
            await asyncio.sleep(2 + attempt * 2)
    raise RuntimeError("edge-tts failed after 4 retries")


def get_duration(file_path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(file_path),
        ],
        text=True,
    ).strip()
    return max(1.2, float(out))


def render_clip_with_zoompan(img_path: Path, audio_path: Path, duration: float, out_clip: Path, mode: int):
    frames = max(int(duration * FPS), 30)
    if mode % 3 == 0:
        zp = f"zoompan=z='min(zoom+0.0018,1.15)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS}"
    elif mode % 3 == 1:
        zp = f"zoompan=z='1.12':x='(iw-iw/zoom)*(on/{frames})':y='ih/2-(ih/zoom/2)':d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS}"
    else:
        zp = f"zoompan=z='max(1.15-0.0018*on,1.0)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS}"

    subprocess.run(
        [
            "ffmpeg", "-y",
            "-loop", "1", "-t", f"{duration:.2f}", "-i", str(img_path),
            "-i", str(audio_path),
            "-vf", f"scale={WIDTH}:{HEIGHT},{zp},format=yuv420p",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-c:a", "aac", "-b:a", "128k",
            "-shortest", str(out_clip),
        ],
        check=True,
    )



import json, base64
def render_remotion_clip(badge, title, subtitle, img_path, audio_path, duration, out_clip, idx, theme_idx):
    templates = ["card3d", "split", "stack", "kinetic"]
    tpl = templates[idx % len(templates)]
    img_url = ""
    if img_path and Path(img_path).exists():
        mime = "image/jpeg"
        b64 = base64.b64encode(Path(img_path).read_bytes()).decode("ascii")
        img_url = f"data:{mime};base64,{b64}"
    frames = max(60, int(duration * 30))
    props = {"badge": badge, "title": title, "subtitle": subtitle, "imageUrl": img_url, "themeIndex": theme_idx, "template": tpl}
    props_file = Path("remotion_app/props.json")
    props_file.write_text(json.dumps(props, ensure_ascii=False), encoding="utf-8")
    silent_mp4 = Path(str(out_clip) + ".silent.mp4")
    subprocess.run(["npx", "remotion", "render", "src/index.js", "Gk3DReel", str(silent_mp4.resolve()), "--props", str(props_file.resolve()), "--frames", f"0-{frames-1}", "--concurrency=2"], cwd="remotion_app", check=True)
    subprocess.run(["ffmpeg", "-y", "-i", str(silent_mp4), "-i", str(audio_path), "-af", "silenceremove=start_periods=1:start_duration=0.05:start_threshold=-45dB:stop_periods=-1:stop_duration=0.12:stop_threshold=-45dB,loudnorm=I=-16:TP=-1.5:LRA=11", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", str(out_clip)], check=True)

def render_video(data: dict, slot: str) -> Path:
    theme_name = random.choice(list(THEMES.keys()))
    theme = THEMES[theme_name]
    voice = random.choice(["hi-IN-MadhurNeural", "hi-IN-SwaraNeural"])
    rate = random.choice(["+14%", "+16%", "+18%"])
    print(f"Theme: {theme_name} | Voice: {voice} | Rate: {rate}")

    segments = []

    # Intro segment
    intro_mp3 = TEMP_DIR / "seg_intro.mp3"
    intro_img = TEMP_DIR / "seg_intro.png"
    intro_clip = TEMP_DIR / "seg_intro.mp4"
    asyncio.run(make_tts(f"{data['topic']}। {data['intro_line']}", voice, rate, intro_mp3))
    first_img = TEMP_DIR / "photo_0.jpg"
    fetch_wikimedia_image(data["items"][0]["image_query"], first_img)
    render_remotion_clip("GK EXPRESS", data["topic"], data["intro_line"], first_img, intro_mp3, get_duration(intro_mp3), intro_clip, 0, 0)
    segments.append(intro_clip)

    # Item segments (zero pause)
    for idx, item in enumerate(data["items"], start=1):
        mp3_p = TEMP_DIR / f"seg_{idx}.mp3"
        photo_p = TEMP_DIR / f"photo_{idx}.jpg"
        card_p = TEMP_DIR / f"seg_{idx}.png"
        clip_p = TEMP_DIR / f"seg_{idx}.mp4"

        narration = f"नंबर {item['rank']}, {item['name_hi']}। {item['fact_hi']}।"
        asyncio.run(make_tts(narration, voice, rate, mp3_p))
        fetch_wikimedia_image(item["image_query"], photo_p)
        create_card_frame(
            f"नंबर {item['rank']}",
            item["name_hi"],
            item["fact_hi"],
            photo_p,
            theme,
            card_p,
        )
        render_clip_with_zoompan(card_p, mp3_p, get_duration(mp3_p), clip_p, idx)
        segments.append(clip_p)

    # Outro segment (comment bait)
    outro_mp3 = TEMP_DIR / "seg_outro.mp3"
    outro_img = TEMP_DIR / "seg_outro.png"
    outro_clip = TEMP_DIR / "seg_outro.mp4"
    asyncio.run(make_tts(data["outro_line"], voice, rate, outro_mp3))
    create_card_frame("कमेंट करें", data["topic"], data["outro_line"], first_img, theme, outro_img)
    render_remotion_clip("FOLLOW", data["topic"], data["outro_line"], first_img, outro_mp3, get_duration(outro_mp3), outro_clip, 3, 3)
    segments.append(outro_clip)

    # Concat all clips cleanly (zero silence gap)
    list_file = TEMP_DIR / "concat.txt"
    list_file.write_text("\n".join([f"file '{c.resolve().as_posix()}'" for c in segments]), encoding="utf-8")
    out_mp4 = TEMP_DIR / "short.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-f", "concat", "-safe", "0", "-i", str(list_file),
            "-c", "copy", str(out_mp4),
        ],
        check=True,
    )
    return out_mp4


# ---------------- YOUTUBE UPLOADER ----------------
def upload_to_youtube(video_path: Path, data: dict) -> str:
    creds = Credentials(
        token=None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"],
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        token_uri="https://oauth2.googleapis.com/token",
    )
    creds.refresh(Request())
    youtube = build("youtube", "v3", credentials=creds)
    body = {
        "snippet": {
            "title": data["title"][:95],
            "description": data["description"],
            "tags": ["shorts", "gk", "generalknowledge", "hindigk", "facts"],
            "categoryId": "27",
        },
        "status": {
            "privacyStatus": "public",
            "selfDeclaredMadeForKids": False,
        },
    }
    req = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=MediaFileUpload(str(video_path), chunksize=-1, resumable=True),
    )
    resp = req.execute()
    return resp["id"]


def cleanup():
    if TEMP_DIR.exists():
        shutil.rmtree(TEMP_DIR, ignore_errors=True)
    TEMP_DIR.mkdir(exist_ok=True)


def main():
    slot = get_slot()
    print(f"Starting Listicle GK Shorts Bot for slot: {slot}")
    try:
        used_hashes = get_used_hashes()
        data = generate_listicle_data(slot, used_hashes)
        video_path = render_video(data, slot)
        video_id = upload_to_youtube(video_path, data)
        save_used_hash(data["q_hash"], data["topic"], video_id)
        msg = f"GK Listicle Short Live ({slot})!\nTitle: {data['title']}\nhttps://youtube.com/shorts/{video_id}"
        print(msg)
        send_telegram(msg)
    except Exception as e:
        err = f"GK Bot FAILED ({slot}): {e}"
        print(err)
        send_telegram(err)
        raise
    finally:
        cleanup()


if __name__ == "__main__":
    main()