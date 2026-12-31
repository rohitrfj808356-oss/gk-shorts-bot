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
HISTORY_FILE = Path("used_topics.json")
TEMP_DIR.mkdir(exist_ok=True)

WIDTH = 720
HEIGHT = 1280
FPS = 30

# Fallback pool (jab OpenRouter down ho ya key missing ho)
TOPICS = [
    {
        "category": "ENGINEERING EXPLAINER",
        "machine": "helicopter",
        "topic": "Helicopter Kaise Udta Hai",
        "hook_title": "Ek Dibbe Pe Bada Pankha!",
        "hook_sub": "Seedha pankha lagao to dibba ulta ghoomne lagega!",
        "outro_line": "Aur ise banane ke liye humne sabse pehle kya kiya tha?",
        "scenes": [
            {
                "voice_text": "Ek dibbe ke upar bada pankha laga do. Lo bhai, helicopter taiyaar! Lekin jaise hi pankha ghoomega, dibba ulti taraf ghoomne lagega aur tum lattu ban jaoge.",
                "manim_body": """
title = Text("PROBLEM 1: ULTA GHOOMNA", font_size=32, color=YELLOW, weight=BOLD).to_edge(UP, buff=1.1)
body = RoundedRectangle(corner_radius=0.2, width=2.4, height=1.5, color=WHITE, fill_color="#e76f51", fill_opacity=0.9)
mast = Line(body.get_top(), body.get_top() + UP * 0.5, color=GRAY, stroke_width=8)
blade = Line(LEFT * 2.1, RIGHT * 2.1, color="#2a9d8f", stroke_width=12).move_to(mast.get_top())
heli = VGroup(body, mast)
arrow = CurvedArrow(body.get_right() + UP * 0.4, body.get_left() + UP * 0.4, color=RED, angle=PI / 1.4)
self.play(Write(title), FadeIn(heli), Create(blade), run_time=0.8)
self.play(Rotate(blade, angle=4 * PI, about_point=blade.get_center(), run_time=2.4), Rotate(heli, angle=-PI / 5, about_point=body.get_center(), run_time=2.4), Create(arrow))
self.wait(0.6)
""",
            },
            {
                "voice_text": "Iska jugaad? Peeche ek lambi poonchh nikalo aur uske kone par chhota pankha laga do. Yeh dibbe ko ulta ghoomne se rokega. Yahi hai Tail Rotor.",
                "manim_body": """
title = Text("FIX 1: TAIL ROTOR", font_size=34, color="#2ec4b6", weight=BOLD).to_edge(UP, buff=1.1)
body = RoundedRectangle(corner_radius=0.2, width=2.2, height=1.4, color=WHITE, fill_color="#2a9d8f", fill_opacity=0.9).shift(LEFT * 0.7)
tail = Line(body.get_right(), body.get_right() + RIGHT * 2.1, color=WHITE, stroke_width=10)
rotor = Circle(radius=0.45, color="#f4a261", stroke_width=8).move_to(tail.get_end())
force = Arrow(rotor.get_center() + DOWN * 0.9, rotor.get_center() + UP * 0.9, color=YELLOW, buff=0)
self.play(Write(title), FadeIn(body), Create(tail), GrowFromCenter(rotor), run_time=0.9)
self.play(Create(force), Rotate(rotor, angle=4 * PI, about_point=rotor.get_center(), run_time=2.2))
self.wait(0.6)
""",
            },
            {
                "voice_text": "Ab aage badhne ke liye pankhe ko halka tircha karna padta hai — yeh kaam karti hai Swash Plate. Aur isi balance se helicopter asli machine ban jata hai.",
                "manim_body": """
title = Text("FIX 2: SWASH PLATE", font_size=34, color="#f4a261", weight=BOLD).to_edge(UP, buff=1.1)
p1 = RoundedRectangle(corner_radius=0.1, width=3.2, height=0.35, color=BLUE, fill_color=BLUE, fill_opacity=0.7).shift(DOWN * 0.4)
p2 = RoundedRectangle(corner_radius=0.1, width=3.2, height=0.35, color=ORANGE, fill_color=ORANGE, fill_opacity=0.7).shift(UP * 0.4)
shaft = Line(DOWN * 2.0, UP * 1.8, color=GRAY, stroke_width=10)
self.play(Write(title), Create(shaft), FadeIn(p1), FadeIn(p2), run_time=0.8)
self.play(Rotate(p2, angle=0.35, about_point=p2.get_center(), run_time=1.2))
self.play(Rotate(p2, angle=-0.7, about_point=p2.get_center(), run_time=1.4))
self.wait(0.6)
""",
            },
            {
                "voice_text": "Aur sabse bada dar: engine band ho jaye toh? Cycle ke freewheel ki tarah blades hawa se ghoomti rehti hain aur helicopter firki ki tarah safe utar sakta hai.",
                "manim_body": """
title = Text("FREEWHEEL SAFETY", font_size=34, color=GREEN, weight=BOLD).to_edge(UP, buff=1.1)
gear = Circle(radius=1.1, color=GREEN, stroke_width=10)
dot = Dot(color=YELLOW, radius=0.14).move_to(gear.get_top())
group = VGroup(gear, dot)
up_arrow1 = Arrow(LEFT * 1.8 + DOWN * 1.2, LEFT * 1.8 + UP * 1.0, color="#00f5d4")
up_arrow2 = Arrow(RIGHT * 1.8 + DOWN * 1.2, RIGHT * 1.8 + UP * 1.0, color="#00f5d4")
self.play(Write(title), Create(group), Create(up_arrow1), Create(up_arrow2), run_time=0.8)
self.play(Rotate(group, angle=4 * PI, about_point=ORIGIN, run_time=2.5))
self.wait(0.6)
""",
            },
            {
                "voice_text": "Ab wahi lakdi ka dibba asli helicopter ban chuka hai. Aur ise banane ke liye humne sabse pehle kya kiya tha?",
                "manim_body": """
title = Text("HELICOPTER READY!", font_size=36, color=YELLOW, weight=BOLD).to_edge(UP, buff=1.1)
circle = Circle(radius=1.4, color="#2ec4b6", stroke_width=10)
check = Text("LOOP!", font_size=48, color=WHITE, weight=BOLD)
self.play(Write(title), GrowFromCenter(circle), Write(check), run_time=0.9)
self.play(circle.animate.scale(1.18), run_time=1.0)
self.play(circle.animate.scale(0.85), run_time=1.0)
self.wait(0.5)
""",
            },
        ],
    }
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


# ---------- OPENROUTER SCRIPT + MANIM CODE GENERATOR ----------

def generate_ai_topic(video_type: str, history: list) -> dict | None:
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        print("OPENROUTER_API_KEY missing, using built-in pool.")
        return None

    model = os.getenv("OPENROUTER_MODEL", "google/gemini-2.0-flash-001").strip()
    blocked_machines = list({i.get("machine", "") for i in history[-120:] if i.get("machine")})
    blocked_topics = [i.get("topic", "") for i in history[-120:] if i.get("topic")]

    scene_count = 8 if video_type == "long" else 5
    prompt = (
        f"Generate 1 UNIQUE Hinglish (Roman script ONLY, ZERO Devanagari) engineering/science explainer video "
        f"about how a real machine works. Tone: energetic friendly dost, short punchy sentences. "
        f"DO NOT repeat these machines: {blocked_machines}. "
        f"DO NOT repeat these topics: {blocked_topics}. "
        f"Return ONLY valid JSON with exact keys: category, machine (single lowercase noun), topic, hook_title, hook_sub, outro_line, "
        f"and scenes (array of EXACTLY {scene_count} objects).\n"
        f"Each scene object MUST have:\n"
        f"1) 'voice_text': punchy 1-2 sentence Hinglish narration (no emojis).\n"
        f"2) 'manim_body': ONLY the Python lines that go INSIDE `def construct(self):` using Manim Community v0.18 basics "
        f"(Text, Circle, Square, RoundedRectangle, Line, Arrow, CurvedArrow, Dot, VGroup, Write, Create, FadeIn, FadeOut, GrowFromCenter, Rotate, self.play, self.wait). "
        f"NO imports, NO class definition, NO external files/SVGs/Tex/MathTex. Keep objects centered inside x in [-2.8,2.8] and y in [-3.5,3.5]. "
        f"Use dark-theme bright colors (YELLOW, ORANGE, BLUE, GREEN, RED, WHITE)."
    )

    url = "https://openrouter.ai/api/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.75,
    }).encode("utf-8")

    for attempt in range(1, 5):
        req = urlrequest.Request(url, data=payload, headers=headers, method="POST")
        try:
            with urlrequest.urlopen(req, timeout=55) as resp:
                raw = json.loads(resp.read().decode("utf-8"))
            text = raw["choices"][0]["message"]["content"].strip()
            text = text.replace("```json", "").replace("```", "").strip()
            data = json.loads(text)

            required = {"category", "machine", "topic", "hook_title", "hook_sub", "outro_line", "scenes"}
            if required.issubset(data.keys()) and len(data["scenes"]) >= 3 and not is_duplicate(data["topic"], data["machine"], history):
                print(f"OPENROUTER_MANIM_TOPIC ({video_type}): {data['topic']} [{data['machine']}]")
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


# ---------- MANIM ANIMATION RENDERER (WITH AUTO-FALLBACK) ----------

def build_manim_script(manim_body: str, script_path: Path):
    indented = "\n".join("        " + line for line in manim_body.strip().splitlines())
    code = f"""from manim import *

config.pixel_width = {WIDTH}
config.pixel_height = {HEIGHT}
config.frame_rate = {FPS}

class AutoScene(Scene):
    def construct(self):
        self.camera.background_color = "#0d1b2a"
{indented}
"""
    script_path.write_text(code, encoding="utf-8")


def render_manim_clip(manim_body: str, title_text: str, out_mp4: Path):
    script_path = out_mp4.with_suffix(".py")
    media_dir = TEMP_DIR / f"manim_{out_mp4.stem}"
    build_manim_script(manim_body, script_path)

    def _run():
        subprocess.run(
            [
                "manim", "-ql",
                "--resolution", f"{WIDTH},{HEIGHT}",
                "--fps", str(FPS),
                "--media_dir", str(media_dir),
                "-o", out_mp4.name,
                str(script_path), "AutoScene",
            ],
            check=True,
            timeout=150,
        )

    try:
        _run()
    except Exception as e:
        print(f"Manim AI code failed ({e}), using safe vector fallback...")
        safe_title = title_text.replace('"', "").replace("'", "")[:38]
        fallback_body = f"""
title = Text("{safe_title}", font_size=30, color=YELLOW, weight=BOLD).to_edge(UP, buff=1.2)
ring = Circle(radius=1.5, color="#2ec4b6", stroke_width=10)
inner = Square(side_length=1.2, color=ORANGE, fill_color=ORANGE, fill_opacity=0.6)
arr1 = Arrow(LEFT * 2.2, LEFT * 1.1, color=WHITE)
arr2 = Arrow(RIGHT * 2.2, RIGHT * 1.1, color=WHITE)
self.play(Write(title), Create(ring), FadeIn(inner), Create(arr1), Create(arr2), run_time=0.8)
self.play(Rotate(inner, angle=2 * PI, run_time=2.5), Rotate(ring, angle=-PI, run_time=2.5))
self.wait(0.5)
"""
        build_manim_script(fallback_body, script_path)
        _run()

    rendered = list(media_dir.rglob(out_mp4.name))
    if not rendered:
        raise RuntimeError(f"Manim output not found for {out_mp4.name}")
    shutil.copy2(rendered[0], out_mp4)


# ---------- TTS + AUDIO CLEAN + SUBTITLES ----------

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


def clean_audio(in_mp3: Path, out_m4a: Path):
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(in_mp3),
            "-af",
            "silenceremove=start_periods=1:start_duration=0.05:start_threshold=-45dB:"
            "stop_periods=-1:stop_duration=0.12:stop_threshold=-45dB,"
            "highpass=f=80,acompressor=threshold=-18dB:ratio=3:attack=5:release=50,"
            "loudnorm=I=-15:TP=-1.2:LRA=9",
            "-c:a", "aac", "-b:a", "192k", str(out_m4a),
        ],
        check=True,
    )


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


def fmt_ass_time(sec: float) -> str:
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def write_chunked_ass(text: str, total_dur: float, ass_path: Path, words_per_chunk: int = 3):
    words = text.split()
    chunks = [" ".join(words[i:i + words_per_chunk]) for i in range(0, len(words), words_per_chunk)] or [text]
    chunk_dur = total_dur / len(chunks)

    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {WIDTH}
PlayResY: {HEIGHT}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Reels,DejaVu Sans,46,&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,-1,0,0,0,100,100,1,0,1,5,2,2,40,40,140,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    t = 0.0
    for idx, ch in enumerate(chunks):
        start = fmt_ass_time(t)
        end = fmt_ass_time(min(total_dur, t + chunk_dur))
        color_tag = r"{\c&H0038F8FF&}" if idx % 2 == 1 else r"{\c&H00FFFFFF&}"
        safe_ch = ch.replace("{", "").replace("}", "").upper()
        lines.append(f"Dialogue: 0,{start},{end},Reels,,0,0,0,,{color_tag}{safe_ch}")
        t += chunk_dur

    ass_path.write_text("\n".join(lines), encoding="utf-8")


def mux_scene(manim_mp4: Path, audio_m4a: Path, text: str, out_clip: Path):
    dur = get_duration(audio_m4a)
    vid_dur = get_duration(manim_mp4)
    ass_path = out_clip.with_suffix(".ass")
    write_chunked_ass(text, dur, ass_path, words_per_chunk=3)
    ass_escaped = ass_path.resolve().as_posix().replace(":", r"\:")

    # Agar audio video se lamba hai to Manim clip ki speed adjust karo ya last frame hold karo
    pad_sec = max(0.0, dur - vid_dur + 0.2)
    vf = f"tpad=stop_mode=clone:stop_duration={pad_sec:.2f},subtitles='{ass_escaped}',format=yuv420p"

    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", str(manim_mp4),
            "-i", str(audio_m4a),
            "-vf", vf,
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
            "-c:a", "aac", "-b:a", "192k",
            "-shortest", str(out_clip),
        ],
        check=True,
    )


def render_video(data: dict, video_type: str) -> Path:
    voice = "hi-IN-MadhurNeural"
    rate = "+10%" if video_type == "long" else "+15%"
    print(f"Rendering MANIM [{video_type.upper()}]: {data['topic']} | Voice: {voice} | Rate: {rate}")

    clips = []
    for i, sc in enumerate(data["scenes"], start=1):
        raw_mp3 = TEMP_DIR / f"sc_{i}_raw.mp3"
        clean_m4a = TEMP_DIR / f"sc_{i}.m4a"
        manim_mp4 = TEMP_DIR / f"sc_{i}_manim.mp4"
        final_clip = TEMP_DIR / f"sc_{i}.mp4"

        asyncio.run(make_tts(sc["voice_text"], voice, rate, raw_mp3))
        clean_audio(raw_mp3, clean_m4a)
        render_manim_clip(sc["manim_body"], data["topic"], manim_mp4)
        mux_scene(manim_mp4, clean_m4a, sc["voice_text"], final_clip)
        clips.append(final_clip)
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
    print(f"FINAL_MANIM_VIDEO_READY: {out_mp4}")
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
        title = f"{data['topic']} #shorts #animation #engineering"[:95]
        tags = ["shorts", "animation", "manim", "engineering", "how it works", "hindi science"]
        url_prefix = "https://youtube.com/shorts/"
    else:
        title = f"{data['topic']} | Animation Se Zero Se Samjho"[:95]
        tags = ["engineering explainer", "animation", "how things work hindi", "science"]
        url_prefix = "https://youtu.be/"

    description = (
        f"{data['hook_title']}\n"
        f"{data['hook_sub']}\n\n"
        f"{data['outro_line']}\n\n"
        f"#shorts #animation #engineering #science #howitworks #india"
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
    send_telegram(f"New MANIM {args.type.upper()} Uploaded!\nTopic: {data['topic']}\n{link}")
    cleanup()


if __name__ == "__main__":
    main()