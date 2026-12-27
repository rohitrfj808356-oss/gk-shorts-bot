import asyncio
import hashlib
import json
import os
import random
import shutil
import subprocess
import time
from pathlib import Path
from urllib import request as urlrequest

import edge_tts

TEMP_DIR = Path("temp_gk")
REMOTION_DIR = Path("remotion_app")
HISTORY_FILE = Path("used_topics.json")
TEMP_DIR.mkdir(exist_ok=True)

TOPICS = [
    {
        "category": "WORLD GEOGRAPHY",
        "topic": "Duniya Ke 7 Mahadweep",
        "intro_line": "Kya aapko pata hai duniya mein 7 continents hain aur sabse bada Asia hai? Chaliye 30 seconds mein dekhte hain!",
        "stat": "7",
        "stat_label": "CONTINENTS",
        "donut_pct": "30",
        "donut_label": "EARTH LAND COVERED BY ASIA",
        "donut_sub": "Asia akela duniya ka lagbhag 30% land area cover karta hai!",
        "chart": [
            {"label": "Asia", "value": 44},
            {"label": "Africa", "value": 30},
            {"label": "N. America", "value": 24},
            {"label": "S. America", "value": 18},
            {"label": "Antarctica", "value": 14},
            {"label": "Europe", "value": 10},
            {"label": "Australia", "value": 8},
        ],
        "hook_title": "Ek Continent Jisme Desert Nahi!",
        "hook_sub": "Europe akela aisa continent hai jisme koi bhi desert nahi hai!",
        "outro_line": "Aapka favourite continent kaunsa hai? Comment mein likhein aur follow karein!",
    },
    {
        "category": "INDIA GK",
        "topic": "Bharat Ke Top 5 Sabse Bade Rajya",
        "intro_line": "Area ke hisaab se Bharat ke top 5 sabse bade rajya kaunse hain? Chaliye compare karte hain!",
        "stat": "28",
        "stat_label": "INDIAN STATES",
        "donut_pct": "10",
        "donut_label": "INDIA AREA IN RAJASTHAN",
        "donut_sub": "Rajasthan akela Bharat ka lagbhag 10.4% area cover karta hai!",
        "chart": [
            {"label": "Rajasthan", "value": 342},
            {"label": "Madhya Pradesh", "value": 308},
            {"label": "Maharashtra", "value": 307},
            {"label": "Uttar Pradesh", "value": 243},
            {"label": "Gujarat", "value": 196},
        ],
        "hook_title": "Rajasthan Hai Number 1!",
        "hook_sub": "Area mein Rajasthan sabse bada aur Goa sabse chhota rajya hai!",
        "outro_line": "Aap kis rajya se ye video dekh rahe hain? Comment mein zaroor batayein!",
    },
    {
        "category": "WORLD GK",
        "topic": "Duniya Ke 5 Sabse Bade Mahasagar",
        "intro_line": "Duniya ke 5 sabse bade oceans kaunse hain? Number 1 itna bada hai ki usmein saare continents sama sakte hain!",
        "stat": "5",
        "stat_label": "OCEANS",
        "donut_pct": "46",
        "donut_label": "OCEAN AREA IN PACIFIC",
        "donut_sub": "Pacific Ocean akela duniya ke lagbhag 46% paani ko cover karta hai!",
        "chart": [
            {"label": "Pacific", "value": 165},
            {"label": "Atlantic", "value": 106},
            {"label": "Indian", "value": 70},
            {"label": "Southern", "value": 20},
            {"label": "Arctic", "value": 14},
        ],
        "hook_title": "Mariana Trench Yahin Hai!",
        "hook_sub": "Pacific Ocean duniya ka sabse bada aur sabse gehra mahasagar hai!",
        "outro_line": "Aise hi daily GK Shorts ke liye channel ko subscribe karein!",
    },
    {
        "category": "SCIENCE & SPACE",
        "topic": "Solar System Ke Sabse Bade Planets",
        "intro_line": "Solar system ke 5 sabse bade grah kaunse hain? Chaliye unka size compare karte hain!",
        "stat": "8",
        "stat_label": "PLANETS",
        "donut_pct": "70",
        "donut_label": "PLANET MASS IN JUPITER",
        "donut_sub": "Jupiter akela baaki sabhi grahon ke total mass se zyada bhaari hai!",
        "chart": [
            {"label": "Jupiter", "value": 140},
            {"label": "Saturn", "value": 116},
            {"label": "Uranus", "value": 51},
            {"label": "Neptune", "value": 49},
            {"label": "Earth", "value": 13},
        ],
        "hook_title": "Jupiter Sabse Bada Grah Hai!",
        "hook_sub": "Jupiter ke andar 1300 se zyada Earth aaram se sama sakti hain!",
        "outro_line": "Aapko space facts pasand hain to comment mein 'SPACE' likhein!",
    },
    {
        "category": "INDIA GEOGRAPHY",
        "topic": "Bharat Ki Sabse Lambi Nadiyan",
        "intro_line": "Bharat mein behne wali sabse lambi nadiyan kaunsi hain? Dekhiye rank aur length comparison!",
        "stat": "2525",
        "stat_label": "KM GANGA LENGTH",
        "donut_pct": "26",
        "donut_label": "INDIA BASIN COVERED",
        "donut_sub": "Ganga Bharat ki sabse lambi nadi hai jiski lambai 2525 km hai!",
        "chart": [
            {"label": "Ganga", "value": 2525},
            {"label": "Godavari", "value": 1465},
            {"label": "Krishna", "value": 1400},
            {"label": "Yamuna", "value": 1376},
            {"label": "Narmada", "value": 1312},
        ],
        "hook_title": "Godavari Ko Dakshin Ganga Kehte Hain!",
        "hook_sub": "Ganga ke baad Bharat ki doosri sabse lambi nadi Godavari hai!",
        "outro_line": "Aapke shehar ke paas kaunsi nadi behti hai? Comment mein batayein!",
    },
]


def load_used_hashes() -> set:
    if HISTORY_FILE.exists():
        try:
            return set(json.loads(HISTORY_FILE.read_text(encoding="utf-8")))
        except Exception:
            return set()
    return set()


def save_used_hash(topic_hash: str):
    used = load_used_hashes()
    used.add(topic_hash)
    HISTORY_FILE.write_text(json.dumps(sorted(used), indent=2), encoding="utf-8")


def topic_hash(topic_name: str) -> str:
    return hashlib.md5(topic_name.strip().lower().encode("utf-8")).hexdigest()[:12]


def generate_ai_topic(used_hashes: set) -> dict | None:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    prompt = (
        "Generate 1 unique, high-retention Indian GK or World Geography topic in HINGLISH (Roman script ONLY, zero Devanagari). "
        "Return ONLY valid JSON with exact keys: category, topic, intro_line, stat, stat_label, donut_pct (string number 10-95), "
        "donut_label, donut_sub, chart (array of 5 objects with label and numeric value sorted descending), "
        "hook_title, hook_sub, outro_line."
    )
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={api_key}"
    payload = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
    req = urlrequest.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urlrequest.urlopen(req, timeout=25) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
        text = raw["candidates"][0]["content"]["parts"][0]["text"].strip()
        text = text.replace("```json", "").replace("```", "").strip()
        data = json.loads(text)
        required = {"category", "topic", "intro_line", "stat", "stat_label", "donut_pct", "donut_label", "donut_sub", "chart", "hook_title", "hook_sub", "outro_line"}
        if required.issubset(data.keys()) and topic_hash(data["topic"]) not in used_hashes:
            print(f"AI_TOPIC_GENERATED: {data['topic']}")
            return data
    except Exception as e:
        print(f"AI topic skipped ({e}), using built-in pool.")
    return None


def pick_topic() -> dict:
    used = load_used_hashes()
    ai_topic = generate_ai_topic(used)
    if ai_topic:
        return ai_topic

    unused = [t for t in TOPICS if topic_hash(t["topic"]) not in used]
    if not unused:
        HISTORY_FILE.unlink(missing_ok=True)
        unused = TOPICS[:]
    return random.choice(unused)


async def make_tts(text: str, voice: str, rate: str, out_mp3: Path, retries: int = 3):
    for attempt in range(1, retries + 1):
        try:
            comm = edge_tts.Communicate(text=text, voice=voice, rate=rate)
            await comm.save(str(out_mp3))
            if out_mp3.exists() and out_mp3.stat().st_size > 1000:
                return
        except Exception as e:
            print(f"TTS retry {attempt}/{retries} failed: {e}")
            time.sleep(2 * attempt)
    raise RuntimeError(f"TTS failed after {retries} attempts for: {text[:40]}")


def get_duration(media_path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(media_path),
        ],
        text=True,
    ).strip()
    return float(out)


def render_scene(props: dict, audio_path: Path, out_clip: Path):
    dur = get_duration(audio_path)
    frames = max(60, int(dur * 30) + 6)
    silent_mp4 = out_clip.with_suffix(".silent.mp4")
    props_file = REMOTION_DIR / "props.json"
    props_file.write_text(json.dumps(props, ensure_ascii=False), encoding="utf-8")

    subprocess.run(
        [
            "npx",
            "remotion",
            "render",
            "src/index.js",
            "ExplainerReel",
            str(silent_mp4.resolve()),
            "--props",
            str(props_file.resolve()),
            "--frames",
            f"0-{frames - 1}",
            "--concurrency=2",
        ],
        cwd=str(REMOTION_DIR),
        check=True,
    )

    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(silent_mp4),
            "-i",
            str(audio_path),
            "-af",
            "silenceremove=start_periods=1:start_duration=0.05:start_threshold=-45dB:stop_periods=-1:stop_duration=0.10:stop_threshold=-45dB,loudnorm=I=-16:TP=-1.5:LRA=11",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-shortest",
            str(out_clip),
        ],
        check=True,
    )


def render_video(data: dict) -> Path:
    theme_idx = random.randint(0, 3)
    voice = random.choice(["hi-IN-MadhurNeural", "hi-IN-SwaraNeural"])
    rate = random.choice(["+15%", "+16%", "+18%"])
    print(f"Topic: {data['topic']} | Theme: {theme_idx} | Voice: {voice} | Rate: {rate}")

    top_items = data["chart"][:3]
    top_summary = (
        f"Sabse upar hai {top_items[0]['label']}, uske baad {top_items[1]['label']} aur {top_items[2]['label']}."
        if len(top_items) >= 3
        else f"Number 1 hai {top_items[0]['label']}."
    )

    scenes = [
        {
            "template": "hook_cards",
            "title": data["hook_title"],
            "subtitle": data["hook_sub"],
            "caption": data["intro_line"],
            "voice_text": data["intro_line"],
        },
        {
            "template": "big_counter",
            "title": data["topic"],
            "bigStat": str(data["stat"]),
            "statLabel": data["stat_label"],
            "subtitle": f"Total {data['stat']} {data['stat_label']} — chaliye rank wise dekhte hain!",
            "caption": f"Total {data['stat']} {data['stat_label']} — chaliye rank wise dekhte hain!",
            "voice_text": f"Total {data['stat']} {data['stat_label']} — chaliye rank wise dekhte hain!",
        },
        {
            "template": "bar_chart",
            "title": f"{data['topic']} — Comparison",
            "chartItems": data["chart"],
            "subtitle": f"Number 1: {data['chart'][0]['label']}",
            "caption": top_summary,
            "voice_text": top_summary,
        },
        {
            "template": "donut_stat",
            "title": data["donut_label"],
            "bigStat": str(data["donut_pct"]),
            "statLabel": data["donut_label"],
            "subtitle": data["donut_sub"],
            "caption": data["donut_sub"],
            "voice_text": data["donut_sub"],
        },
        {
            "template": "hook_cards",
            "title": "Follow For Daily GK!",
            "subtitle": data["outro_line"],
            "caption": data["outro_line"],
            "voice_text": data["outro_line"],
        },
    ]

    clips = []
    for i, sc in enumerate(scenes, start=1):
        mp3_p = TEMP_DIR / f"sc_{i}.mp3"
        clip_p = TEMP_DIR / f"sc_{i}.mp4"
        asyncio.run(make_tts(sc["voice_text"], voice, rate, mp3_p))
        props = {
            "badge": "GK EXPRESS",
            "category": data["category"],
            "title": sc["title"],
            "subtitle": sc["subtitle"],
            "caption": sc["caption"],
            "template": sc["template"],
            "bigStat": sc.get("bigStat", "7"),
            "statLabel": sc.get("statLabel", "FACT"),
            "chartItems": sc.get("chartItems", []),
            "themeIndex": theme_idx,
        }
        render_scene(props, mp3_p, clip_p)
        clips.append(clip_p)

    concat_file = TEMP_DIR / "concat.txt"
    concat_file.write_text(
        "\n".join(f"file '{c.resolve().as_posix()}'" for c in clips),
        encoding="utf-8",
    )
    out_mp4 = TEMP_DIR / "short.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file), "-c", "copy", str(out_mp4)],
        check=True,
    )
    print(f"FINAL_VIDEO_READY: {out_mp4}")
    return out_mp4


def upload_to_youtube(video_path: Path, data: dict) -> str:
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    creds = Credentials(
        token=None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"],
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        token_uri="https://oauth2.googleapis.com/token",
    )
    creds.refresh(Request())
    youtube = build("youtube", "v3", credentials=creds)

    title = f"{data['topic']} #shorts #gk #generalknowledge"[:95]
    description = (
        f"{data['intro_line']}\n\n"
        f"{data['hook_sub']}\n\n"
        f"Subscribe for Daily GK Shorts!\n#shorts #gk #gkexpress #generalknowledge #india"
    )
    body = {
        "snippet": {
            "title": title,
            "description": description,
            "tags": ["gk", "shorts", "gk express", "general knowledge", "india gk", "hinglish gk"],
            "categoryId": "27",
        },
        "status": {
            "privacyStatus": "public",
            "selfDeclaredMadeForKids": False,
        },
    }
    media = MediaFileUpload(str(video_path), chunksize=-1, resumable=True)
    req = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    res = req.execute()
    vid_id = res["id"]
    print(f"UPLOADED_YOUTUBE: https://youtube.com/shorts/{vid_id}")
    return vid_id


def send_telegram(msg: str):
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        return
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = json.dumps({"chat_id": chat_id, "text": msg}).encode("utf-8")
    req = urlrequest.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
    try:
        urlrequest.urlopen(req, timeout=15)
    except Exception as e:
        print(f"Telegram notify failed: {e}")


def cleanup():
    if TEMP_DIR.exists():
        shutil.rmtree(TEMP_DIR, ignore_errors=True)
    TEMP_DIR.mkdir(exist_ok=True)


def main():
    data = pick_topic()
    video_path = render_video(data)
    vid_id = upload_to_youtube(video_path, data)
    save_used_hash(topic_hash(data["topic"]))
    send_telegram(f"New GK Short Uploaded!\nTopic: {data['topic']}\nhttps://youtube.com/shorts/{vid_id}")
    cleanup()


if __name__ == "__main__":
    main()