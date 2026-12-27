import asyncio
import json
import os
import random
import subprocess
from pathlib import Path
import edge_tts

TEMP_DIR = Path("temp_gk")
REMOTION_DIR = Path("remotion_app")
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
        "donut_sub": "Asia akela duniya ka 30% land cover karta hai!",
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
        "hook_sub": "Europe akela continent hai jisme koi desert nahi hai!",
        "outro_line": "Aapka favourite continent kaunsa hai? Comment mein likhein aur follow karein!",
    },
    {
        "category": "INDIA GK",
        "topic": "Bharat Ke Sabse Bade Rajya",
        "intro_line": "Area ke hisaab se Bharat ke top 5 sabse bade rajya kaunse hain? Chaliye compare karte hain!",
        "stat": "28",
        "stat_label": "STATES",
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
        "hook_sub": "Area mein Rajasthan sabse bada aur Goa sabse chhota state hai!",
        "outro_line": "Aap kis rajya se ye video dekh rahe hain? Comment mein batayein!",
    },
]


async def make_tts(text: str, voice: str, rate: str, out_mp3: Path):
    comm = edge_tts.Communicate(text=text, voice=voice, rate=rate)
    await comm.save(str(out_mp3))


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


def render_video():
    data = random.choice(TOPICS)
    theme_idx = random.randint(0, 3)
    voice = random.choice(["hi-IN-MadhurNeural", "hi-IN-SwaraNeural"])
    rate = "+16%"
    print(f"Topic: {data['topic']} | Theme: {theme_idx} | Voice: {voice}")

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
            "bigStat": data["stat"],
            "statLabel": data["stat_label"],
            "subtitle": f"Total {data['stat']} {data['stat_label']} in this list!",
            "caption": f"Total {data['stat']} {data['stat_label']} — chaliye rank wise dekhte hain!",
            "voice_text": f"Total {data['stat']} {data['stat_label']} — chaliye rank wise dekhte hain!",
        },
        {
            "template": "bar_chart",
            "title": f"{data['topic']} — Comparison",
            "chartItems": data["chart"],
            "subtitle": f"Number 1: {data['chart'][0]['label']}",
            "caption": f"Sabse upar hai {data['chart'][0]['label']}, uske baad {data['chart'][1]['label']} aur {data['chart'][2]['label']}.",
            "voice_text": f"Sabse upar hai {data['chart'][0]['label']}, uske baad {data['chart'][1]['label']} aur {data['chart'][2]['label']}.",
        },
        {
            "template": "donut_stat",
            "title": data["donut_label"],
            "bigStat": data["donut_pct"],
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


if __name__ == "__main__":
    render_video()