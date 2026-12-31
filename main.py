import argparse
import asyncio
import hashlib
import json
import os
import random
import shutil
import subprocess
import time
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path
from urllib import request as urlrequest

import edge_tts

TEMP_DIR = Path("temp_gk")
REMOTION_DIR = Path("remotion_app")
HISTORY_FILE = Path("used_topics.json")
TEMP_DIR.mkdir(exist_ok=True)

# Fallback pool (jab OpenRouter API down ho ya key missing ho)
TOPICS = [
    {
        "category": "ENGINEERING EXPLAINER",
        "machine": "helicopter",
        "topic": "Helicopter Kaise Udta Hai",
        "hook_title": "Ek Dibbe Pe Bada Pankha!",
        "hook_sub": "Seedha pankha lagao to dibba ulta ghoomne lagega!",
        "stat": "6",
        "stat_label": "CORE PROBLEMS SOLVED",
        "donut_pct": "100",
        "donut_label": "AUTOROTATION SAFE LANDING",
        "donut_sub": "Engine band hone par bhi cycle ke freewheel ki tarah blades ghoomti rehti hain!",
        "chart": [
            {"label": "Tail Rotor", "value": 95},
            {"label": "Swash Plate", "value": 90},
            {"label": "Blade Hinge", "value": 85},
            {"label": "Gearbox", "value": 80},
            {"label": "Freewheel", "value": 75},
        ],
        "scenes": [
            {
                "template": "hook_cards",
                "title": "Ek Dibbe Pe Pankha!",
                "subtitle": "Problem 1: Ulta Ghoomna",
                "voice_text": "Ek dibbe ke upar bada pankha laga do. Lo bhai, helicopter taiyaar! Lekin jaise hi pankha ghoomega, dibba ulti taraf ghoomne lagega aur tum lattu ban jaoge.",
            },
            {
                "template": "big_counter",
                "title": "Fix 1: Tail Rotor",
                "bigStat": "1",
                "statLabel": "TAIL ROTOR",
                "subtitle": "Peeche chhota pankha",
                "voice_text": "Iska jugaad? Peeche ek lambi poonchh nikalo aur uske kone par chhota pankha laga do. Yeh dibbe ko ulta ghoomne se rokega. Yahi hai Tail Rotor.",
            },
            {
                "template": "bar_chart",
                "title": "Helicopter Ka Dimag: Key Parts",
                "subtitle": "Har part ek problem ka tod",
                "voice_text": "Aage jaane ke liye pankhe ko tircha karna padta hai — yeh kaam karti hai Swash Plate. Aur ek taraf zyada lift ko balance karta hai darwaze jaisa Blade Hinge.",
            },
            {
                "template": "donut_stat",
                "title": "Engine Band Ho Jaye Toh?",
                "bigStat": "100",
                "statLabel": "FREEWHEEL SAFETY",
                "subtitle": "Cycle ke pedal wala jugaad",
                "voice_text": "Sabse bada dar: engine band ho jaye toh? Cycle ka pedal band karne par bhi pahiya ghoomta hai na? Bilkul waise hi Freewheel ki wajah se helicopter firki ki tarah safe utar sakta hai.",
            },
            {
                "template": "hook_cards",
                "title": "Seamless Loop!",
                "subtitle": "Dobara dekho kaise bana",
                "voice_text": "Ab wahi lakdi ka dibba asli helicopter ban chuka hai. Aur ise banane ke liye humne sabse pehle kya kiya tha?",
            },
        ],
        "outro_line": "Aur ise banane ke liye humne sabse pehle kya kiya tha?",
    },
    {
        "category": "EVERYDAY TECH",
        "machine": "pressure_cooker",
        "topic": "Pressure Cooker Kaise Kaam Karta Hai",
        "hook_title": "Bhaap Se Dal Jaldi Kaise Pakti Hai?",
        "hook_sub": "Paani 100C nahi, 120C pe ubalta hai!",
        "stat": "120",
        "stat_label": "DEGREES CELSIUS",
        "donut_pct": "70",
        "donut_label": "TIME SAVED VS OPEN POT",
        "donut_sub": "Pressure badhne se paani ka boiling point upar chala jata hai!",
        "chart": [
            {"label": "Steam Lock", "value": 100},
            {"label": "Boiling 120C", "value": 92},
            {"label": "Whistle Valve", "value": 84},
            {"label": "Safety Plug", "value": 78},
            {"label": "Rubber Gasket", "value": 70},
        ],
        "scenes": [
            {
                "template": "hook_cards",
                "title": "Khule Bartan Ki Problem",
                "subtitle": "100C ke baad paani udd jata hai",
                "voice_text": "Khule patile mein dal pakane jaoge toh paani 100 degree par hi bhaap banke udd jayega. Garmi badhaoge bhi toh dal jaldi nahi galegi.",
            },
            {
                "template": "big_counter",
                "title": "Fix: Dhakkan Seal",
                "bigStat": "120",
                "statLabel": "C BOILING POINT",
                "subtitle": "Rubber Gasket ka kamaal",
                "voice_text": "Jugaad simple hai: upar tight rubber gasket wala dhakkan laga do. Bhaap bahar nahi nikal payegi toh pressure badhega, aur paani 100 ke bajaye 120 degree par ublega.",
            },
            {
                "template": "donut_stat",
                "title": "Leaking Valve = Seeti!",
                "bigStat": "70",
                "statLabel": "TIME SAVED %",
                "subtitle": "Zyada pressure ho toh blast rokta hai",
                "voice_text": "Lekin agar bhaap bahar hi na nikli toh cooker fat sakta hai. Isliye upar bhaari weight valve laga diya — pressure limit cross hote hi wo Pee karke extra bhaap nikaal deta hai.",
            },
            {
                "template": "bar_chart",
                "title": "Cooker Ke 5 Security Guards",
                "subtitle": "Har part ek suraksha kawach",
                "voice_text": "Gasket, Steam Lock, Whistle Valve aur Safety Plug — sab milkar cooker ko bomb banne se bachaate hain aur aapka time 70 percent tak bachate hain.",
            },
            {
                "template": "hook_cards",
                "title": "Agla Jugaad?",
                "subtitle": "Comment mein machine ka naam likho!",
                "voice_text": "Ab pata chala cooker seeti kyun maarta hai? Aur yeh sab shuru hua tha kis problem se?",
            },
        ],
        "outro_line": "Ab pata chala cooker seeti kyun maarta hai?",
    },
]


# ---------- 3-LAYER ANTI-REPEAT SYSTEM ----------

def load_history() -> list:
    if HISTORY_FILE.exists():
        try:
            data = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
            if isinstance(data, list):
                if data and isinstance(data[0], str):
                    return [{"hash": h, "machine": "", "topic": ""} for h in data]
                return data
        except Exception:
            pass
    return []


def topic_hash(topic_name: str) -> str:
    return hashlib.md5(topic_name.strip().lower().encode("utf-8")).hexdigest()[:12]


def save_used_topic(topic: str, machine: str, video_type: str):
    history = load_history()
    history.append({
        "hash": topic_hash(topic),
        "machine": machine.strip().lower(),
        "topic": topic.strip(),
        "type": video_type,
        "date": datetime.now().strftime("%Y-%m-%d"),
    })
    HISTORY_FILE.write_text(json.dumps(history, indent=2, ensure_ascii=False), encoding="utf-8")


def is_duplicate(new_topic: str, new_machine: str, history: list, threshold: float = 0.65) -> bool:
    new_h = topic_hash(new_topic)
    new_m = new_machine.strip().lower()
    new_t = new_topic.strip().lower()
    for item in history:
        if item.get("hash") == new_h:
            return True
        if new_m and item.get("machine", "").lower() == new_m:
            return True
        old_t = item.get("topic", "").lower()
        if old_t and SequenceMatcher(None, new_t, old_t).ratio() >= threshold:
            return True
    return False


# ---------- OPENROUTER SCRIPT GENERATOR (@learnwithdev.hq style) ----------

def generate_ai_topic(video_type: str, history: list) -> dict | None:
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        print("OPENROUTER_API_KEY missing, using built-in pool.")
        return None

    model = os.getenv("OPENROUTER_MODEL", "google/gemini-2.0-flash-001").strip()
    blocked_machines = list({i.get("machine", "") for i in history[-120:] if i.get("machine")})
    blocked_topics = [i.get("topic", "") for i in history[-120:] if i.get("topic")]

    scene_count = 10 if video_type == "long" else 5
    style_note = (
        "Follow exact 10-beat engineering build-from-scratch structure: "
        "1) Basic DIY jugaad & immediate failure, 2) Fix 1 + technical name at end, "
        "3) Misconception bust + Fix 2, 4) Next problem trap, 5) Cutaway mechanism (Fix 3), "
        "6) Desi everyday analogy (Fix 4), 7) Power/engine problem (Fix 5), "
        "8) Emergency failure safety fix (Fix 6), 9) Transformation into real machine, "
        "10) Seamless loop line linking back to scene 1."
        if video_type == "long"
        else "Follow crisp 5-beat loopable Short structure: "
        "1) Hook + funny failure problem, 2) Simple desi jugaad fix, 3) Hidden trick/analogy, "
        "4) Quick key comparison/stat, 5) Seamless loop ending line."
    )

    prompt = (
        f"Generate 1 UNIQUE, super-engaging Hinglish (Roman script ONLY, ZERO Devanagari) engineering/science explainer "
        f"about how a real machine or everyday tech works. Tone: energetic friendly dost, short punchy sentences, rhetorical questions ('Ji nahi!', 'Kaise?', 'Iska jugaad?'). "
        f"DO NOT repeat these machines: {blocked_machines}. "
        f"DO NOT repeat these topics: {blocked_topics}. "
        f"{style_note}\n"
        f"Return ONLY valid JSON with exact keys:\n"
        f"category (string), machine (single lowercase noun e.g. 'airplane'), topic (string), "
        f"hook_title (string), hook_sub (string), stat (string number), stat_label (string), "
        f"donut_pct (string number 10-100), donut_label (string), donut_sub (string), "
        f"chart (array of 5 objects with 'label' and numeric 'value' sorted descending), "
        f"outro_line (string), "
        f"scenes (array of EXACTLY {scene_count} objects, each with keys: "
        f"'template' (one of: 'hook_cards', 'big_counter', 'bar_chart', 'donut_stat'), "
        f"'title', 'subtitle', 'voice_text' (punchy Hinglish narration), and optional 'bigStat'/'statLabel')."
    )

    url = "https://openrouter.ai/api/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.8,
    }).encode("utf-8")

    for attempt in range(1, 5):
        req = urlrequest.Request(url, data=payload, headers=headers, method="POST")
        try:
            with urlrequest.urlopen(req, timeout=45) as resp:
                raw = json.loads(resp.read().decode("utf-8"))
            text = raw["choices"][0]["message"]["content"].strip()
            text = text.replace("```json", "").replace("```", "").strip()
            data = json.loads(text)

            required = {
                "category", "machine", "topic", "hook_title", "hook_sub",
                "stat", "stat_label", "donut_pct", "donut_label", "donut_sub",
                "chart", "scenes", "outro_line",
            }
            if required.issubset(data.keys()) and not is_duplicate(data["topic"], data["machine"], history):
                print(f"OPENROUTER_TOPIC_GENERATED ({video_type}): {data['topic']} [{data['machine']}]")
                return data
            print(f"Duplicate/invalid AI topic on attempt {attempt}, retrying...")
        except Exception as e:
            print(f"OpenRouter attempt {attempt} failed: {e}")
            time.sleep(2)

    return None


def pick_topic(video_type: str) -> dict:
    history = load_history()
    ai_topic = generate_ai_topic(video_type, history)
    if ai_topic:
        return ai_topic

    unused = [t for t in TOPICS if not is_duplicate(t["topic"], t["machine"], history)]
    if not unused:
        HISTORY_FILE.write_text("[]", encoding="utf-8")
        unused = TOPICS[:]
    return random.choice(unused)


# ---------- TTS WITH AUTO-FALLBACK (EDGE-TTS + GTTS BACKUP) ----------

async def make_tts(text: str, voice: str, rate: str, out_mp3: Path, retries: int = 4):
    voices = [voice, "hi-IN-SwaraNeural", "en-IN-NeerjaNeural"]
    for attempt in range(1, retries + 1):
        current_voice = voices[min(attempt - 1, len(voices) - 1)]
        try:
            comm = edge_tts.Communicate(text=text, voice=current_voice, rate=rate)
            await comm.save(str(out_mp3))
            if out_mp3.exists() and out_mp3.stat().st_size > 1000:
                return
        except Exception as e:
            print(f"TTS retry {attempt}/{retries} ({current_voice}) failed: {e}")
            await asyncio.sleep(3 * attempt)

    # Final fallback: gTTS (agar edge-tts block ho jaye to job fail na ho)
    try:
        from gtts import gTTS
        tts = gTTS(text=text, lang="hi", slow=False)
        tts.save(str(out_mp3))
        if out_mp3.exists() and out_mp3.stat().st_size > 1000:
            print("TTS_FALLBACK_USED: gTTS")
            return
    except Exception as e:
        print(f"gTTS fallback failed: {e}")

    raise RuntimeError(f"TTS failed after {retries} attempts for: {text[:40]}")


def get_duration(media_path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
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
            "npx", "remotion", "render", "src/index.js", "ExplainerReel",
            str(silent_mp4.resolve()),
            "--props", str(props_file.resolve()),
            "--frames", f"0-{frames - 1}",
            "--concurrency=2",
        ],
        cwd=str(REMOTION_DIR),
        check=True,
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(silent_mp4), "-i", str(audio_path),
            "-af", "silenceremove=start_periods=1:start_duration=0.05:start_threshold=-45dB:stop_periods=-1:stop_duration=0.10:stop_threshold=-45dB,loudnorm=I=-16:TP=-1.5:LRA=11",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest",
            str(out_clip),
        ],
        check=True,
    )


def render_video(data: dict, video_type: str) -> Path:
    theme_idx = random.randint(0, 3)
    voice = "hi-IN-MadhurNeural"
    rate = "+10%" if video_type == "long" else "+16%"
    print(f"Rendering [{video_type.upper()}]: {data['topic']} | Theme: {theme_idx} | Voice: {voice} | Rate: {rate}")

    clips = []
    for i, sc in enumerate(data["scenes"], start=1):
        mp3_p = TEMP_DIR / f"sc_{i}.mp3"
        clip_p = TEMP_DIR / f"sc_{i}.mp4"
        asyncio.run(make_tts(sc["voice_text"], voice, rate, mp3_p))

        props = {
            "badge": "TECH JUGAAD" if video_type == "long" else "GK EXPRESS",
            "category": data["category"],
            "title": sc.get("title", data["topic"]),
            "subtitle": sc.get("subtitle", ""),
            "caption": sc["voice_text"],
            "template": sc.get("template", "hook_cards"),
            "bigStat": str(sc.get("bigStat", data["stat"])),
            "statLabel": sc.get("statLabel", data["stat_label"]),
            "chartItems": data.get("chart", []),
            "themeIndex": theme_idx,
        }
        render_scene(props, mp3_p, clip_p)
        clips.append(clip_p)
        time.sleep(1)

    concat_file = TEMP_DIR / "concat.txt"
    concat_file.write_text(
        "\n".join(f"file '{c.resolve().as_posix()}'" for c in clips),
        encoding="utf-8",
    )
    out_mp4 = TEMP_DIR / f"{video_type}.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file), "-c", "copy", str(out_mp4)],
        check=True,
    )
    print(f"FINAL_VIDEO_READY: {out_mp4}")
    return out_mp4


# ---------- YOUTUBE UPLOAD & TELEGRAM ----------

def upload_to_youtube(video_path: Path, data: dict, video_type: str) -> str:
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

    if video_type == "short":
        title = f"{data['topic']} #shorts #science #engineering"[:95]
        tags = ["shorts", "engineering", "how it works", "hindi science", "gk express"]
        url_prefix = "https://youtube.com/shorts/"
    else:
        title = f"{data['topic']} | Zero Se Samjho (Full Explainer)"[:95]
        tags = ["engineering explainer", "how things work hindi", "science", "technology"]
        url_prefix = "https://youtu.be/"

    description = (
        f"{data['hook_title']}\n"
        f"{data['hook_sub']}\n\n"
        f"{data['outro_line']}\n\n"
        f"#shorts #engineering #science #howitworks #india"
    )
    body = {
        "snippet": {
            "title": title,
            "description": description,
            "tags": tags,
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
    print(f"UPLOADED_YOUTUBE: {url_prefix}{vid_id}")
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
    parser = argparse.ArgumentParser()
    parser.add_argument("--type", choices=["short", "long"], default="short")
    args = parser.parse_args()

    data = pick_topic(args.type)
    video_path = render_video(data, args.type)
    vid_id = upload_to_youtube(video_path, data, args.type)
    save_used_topic(data["topic"], data["machine"], args.type)

    link = f"https://youtube.com/shorts/{vid_id}" if args.type == "short" else f"https://youtu.be/{vid_id}"
    send_telegram(f"New {args.type.upper()} Uploaded!\nTopic: {data['topic']}\n{link}")
    cleanup()


if __name__ == "__main__":
    main()