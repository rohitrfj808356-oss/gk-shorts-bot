import argparse
import asyncio
import hashlib
import json
import os
import random
import shutil
import subprocess
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path
from urllib import parse as urlparse
from urllib import request as urlrequest

HISTORY_FILE = Path("used_topics.json")
TEMP_DIR = Path("temp_ai_render")
OUT_VIDEO = Path("output.mp4")

WIDTH = 720
HEIGHT = 1280
FPS = 24

FALLBACK_TOPICS = [
    {
        "category": "3D ENGINEERING",
        "machine": "jet_engine",
        "topic": "Jet Engine Kaise Kaam Karta Hai",
        "hook_title": "Aag Aur Hawa Se Rocket Speed!",
        "hook_sub": "Suck, Squeeze, Bang, Blow!",
        "outro_line": "Aur iska poora secret sirf 4 steps mein tha!",
        "scenes": [
            {
                "voice_text": "Ek pipe ke andar pankha laga do, lo jet engine taiyaar! Lekin hazaaron kilo ka jahaaz hila tak nahi.",
                "image_prompt": "3D isometric cutaway engineering macro of a brushed metal pipe with an orange fan inside attached to a small airplane turbine housing, dark navy studio background",
            },
            {
                "voice_text": "Aage pankhon ki poori line laga do, hawa 40 guna dab jati hai. Yahi hai Compressor.",
                "image_prompt": "3D isometric cutaway engineering render of a jet engine multi-stage compressor with spinning metallic blades and glowing cyan airflow particles, dark navy studio background",
            },
            {
                "voice_text": "Aag ko chhedon wale dibbe mein chhupa do, jisse hawa dheemi hokar ghoomti rahe. Ise kehte hain Combustion Chamber.",
                "image_prompt": "3D cutaway engineering render of a jet engine combustion chamber with glowing orange flame trapped inside perforated copper and heat-discolored titanium casing, dark navy background",
            },
            {
                "voice_text": "Gas ke raaste mein ek aur pankha rakho jo poore engine ko khud ghumata rahe. Yahi hai Turbine.",
                "image_prompt": "3D cutaway of a jet engine rear turbine wheel glowing hot orange connected by a central brushed steel shaft to the front compressor, dramatic studio rim lighting, dark navy background",
            },
            {
                "voice_text": "Bachi garam gas patle munh se nikaalo, bilkul chhute hue gubbaare ki tarah! Ise kehte hain Thrust.",
                "image_prompt": "3D cutaway turbofan jet engine blasting bright orange exhaust flame with heat shimmer out of a tapered nozzle propelling forward, sleek dark studio background",
            },
        ],
    }
]


def load_history() -> list:
    if HISTORY_FILE.exists():
        try:
            data = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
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


def is_duplicate(new_topic: str, new_machine: str, history: list) -> bool:
    for item in history:
        if item.get("hash") == topic_hash(new_topic):
            return True
        if new_machine and item.get("machine", "").lower() == new_machine.lower():
            return True
        old_t = item.get("topic", "").lower()
        if old_t and SequenceMatcher(None, new_topic.lower(), old_t).ratio() >= 0.65:
            return True
    return False


def get_live_free_models(api_key: str) -> list[str]:
    req = urlrequest.Request(
        "https://openrouter.ai/api/v1/models",
        headers={"Authorization": f"Bearer {api_key}"},
    )
    try:
        with urlrequest.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8")).get("data", [])
        free_ids = [
            m["id"]
            for m in data
            if isinstance(m.get("id"), str) and m["id"].endswith(":free")
        ]
        preferred = [
            m for m in free_ids
            if any(k in m.lower() for k in ("gemini", "llama", "qwen", "deepseek", "mistral"))
        ]
        return (preferred + [m for m in free_ids if m not in preferred])[:6]
    except Exception as e:
        print(f"Free model fetch failed: {e}")
        return []


def pick_topic() -> dict:
    history = load_history()
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    blueprint = Path("reference_blueprint.json")
    bp_text = blueprint.read_text(encoding="utf-8") if blueprint.exists() else ""

    if api_key:
        models = get_live_free_models(api_key)
        prompt = (
            f"Generate 1 UNIQUE Hinglish (Roman script ONLY, zero Devanagari) 3D engineering explainer video "
            f"about how a real machine works. Do NOT repeat: {[i.get('machine') for i in history[-80:]]}. "
            f"{bp_text}\n"
            f"Return ONLY valid JSON with keys: category, machine, topic, hook_title, hook_sub, outro_line, "
            f"and scenes (array of EXACTLY 10 objects, each with 'voice_text' in punchy Hinglish and "
            f"'image_prompt' in English describing a detailed 3D isometric cutaway render on dark navy studio background, no text)."
        )
        for model_id in models:
            payload = json.dumps({
                "model": model_id,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.75,
            }).encode("utf-8")
            req = urlrequest.Request(
                "https://openrouter.ai/api/v1/chat/completions",
                data=payload,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                method="POST",
            )
            try:
                with urlrequest.urlopen(req, timeout=55) as resp:
                    raw = json.loads(resp.read().decode("utf-8"))
                text = (
                    raw["choices"][0]["message"]["content"]
                    .strip()
                    .replace("```json", "")
                    .replace("```", "")
                    .strip()
                )
                data = json.loads(text)
                if not is_duplicate(data["topic"], data["machine"], history) and data.get("scenes"):
                    print(f"TOPIC_READY ({model_id}): {data['topic']}")
                    return data
            except Exception as e:
                print(f"OpenRouter ({model_id}) failed: {e}")

    return random.choice(FALLBACK_TOPICS)


def generate_ai_image(prompt: str, out_jpg: Path, seed: int):
    realism_stack = (
        "photorealistic macro engineering photography, shot on ARRI Alexa 35 with 50mm anamorphic lens, f/2.8 shallow depth of field, "
        "subtle bokeh background, natural lens chromatic aberration and fine 35mm film grain, "
        "4K PBR materials with micro-scratches, subtle oil smudges, brushed aluminum grain, heat-discolored titanium, dust specks, "
        "subsurface scattering on translucent parts, ray-traced global illumination, caustic light reflections, "
        "SSAO contact shadows, HDRI studio rim lighting with warm key light and cool cyan fill light, "
        "volumetric haze with crisp god rays, ACES filmic tone mapping, high dynamic range, "
        "vertical 9:16 composition, zero text, zero watermark, zero cartoon or blocky shapes"
    )
    full_prompt = f"{prompt}, {realism_stack}"
    hf_token = os.getenv("HF_TOKEN", "").strip()

    # 1) Primary: Hugging Face InferenceClient (Free tier FLUX.1-schnell)
    if hf_token:
        try:
            from huggingface_hub import InferenceClient
            ic = InferenceClient(token=hf_token)
            img = ic.text_to_image(
                full_prompt,
                model="black-forest-labs/FLUX.1-schnell",
            )
            img = img.convert("RGB").resize((WIDTH, HEIGHT))
            img.save(str(out_jpg), "JPEG", quality=92)
            print(f"[IMG] Success via HF FLUX.1-schnell -> {out_jpg.name}")
            return
        except Exception as e:
            print(f"[IMG] HF InferenceClient failed: {e}")

    # 2) Backup: Pollinations
    encoded = urlparse.quote(full_prompt)
    url = f"https://image.pollinations.ai/prompt/{encoded}?width={WIDTH}&height={HEIGHT}&seed={seed}&nologo=true&model=turbo"
    try:
        req = urlrequest.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urlrequest.urlopen(req, timeout=35) as resp:
            img_bytes = resp.read()
        if len(img_bytes) > 5000:
            out_jpg.write_bytes(img_bytes)
            print(f"[IMG] Success via Pollinations -> {out_jpg.name}")
            return
    except Exception as e:
        print(f"[IMG] Pollinations failed ({e}), using local dark-navy card.")

    # 3) Final safe fallback frame
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "lavfi",
            "-i", f"color=c=#0f1d36:s={WIDTH}x{HEIGHT}:d=1",
            "-frames:v", "1", str(out_jpg),
        ],
        check=True,
    )


def image_to_video_hf(img_path: Path, prompt: str, out_mp4: Path) -> bool:
    """
    Free Hugging Face Space (gradio_client) se static 3D cutaway image ko
    3-5 second ki animated video clip mein convert karta hai.
    Auto-detects exact Gradio endpoint & image parameter name.
    """
    try:
        from gradio_client import Client, handle_file
    except ImportError:
        return False

    hf_token = os.getenv("HF_TOKEN", "").strip() or None
    spaces = [
        "Lightricks/LTX-Video-Distilled",
        "hysts/LTX-Video",
    ]
    motion_prompt = (
        f"{prompt}, smooth handheld documentary camera push-in with subtle micro-shake, "
        "realistic heat shimmer and exhaust distortion, floating illuminated dust motes in volumetric god rays, "
        "natural per-pixel motion blur on spinning blades and flowing particles, "
        "dynamic specular highlights sweeping across brushed metal, photorealistic cinema footage"
    )

    for space_id in spaces:
        try:
            print(f"[HF] Trying {space_id}...")
            client = Client(space_id, token=hf_token)

            result = None
            try:
                api_info = client.view_api(return_format="dict")
                endpoints = api_info.get("named_endpoints", {})
                target_ep = None
                for ep_name in ["/image_to_video", "/predict", "/generate"]:
                    if ep_name in endpoints:
                        target_ep = ep_name
                        break
                if not target_ep and endpoints:
                    target_ep = next(iter(endpoints.keys()))

                if target_ep:
                    params = endpoints[target_ep].get("parameters", [])
                    kwargs = {}
                    for p in params:
                        pname = p.get("parameter_name") or p.get("label", "")
                        if "prompt" in pname.lower() and "neg" not in pname.lower():
                            kwargs[pname] = motion_prompt
                        elif any(k in pname.lower() for k in ("image", "img", "input_file")):
                            kwargs[pname] = handle_file(str(img_path))
                    if kwargs:
                        result = client.predict(**kwargs, api_name=target_ep)
            except Exception as inner_e:
                print(f"[HF] Schema inspect failed on {space_id}: {inner_e}")

            vid_file = None
            if isinstance(result, str) and Path(result).exists():
                vid_file = Path(result)
            elif isinstance(result, (list, tuple)) and result:
                first = result[0]
                if isinstance(first, dict) and first.get("video"):
                    vid_file = Path(first["video"])
                elif isinstance(first, str) and Path(first).exists():
                    vid_file = Path(first)
            elif isinstance(result, dict) and result.get("video"):
                vid_file = Path(result["video"])

            if vid_file and vid_file.exists() and vid_file.stat().st_size > 10_000:
                shutil.copy(str(vid_file), str(out_mp4))
                print(f"[HF] Success from {space_id} -> {out_mp4.name}")
                return True
        except Exception as e:
            print(f"[HF] {space_id} failed: {e}")

    return False


def make_tts(text: str, out_mp3: Path):
    import edge_tts

    async def _gen():
        for v in ["hi-IN-MadhurNeural", "hi-IN-SwaraNeural", "en-IN-NeerjaNeural"]:
            try:
                comm = edge_tts.Communicate(text=text, voice=v, rate="+12%")
                await comm.save(str(out_mp3))
                if out_mp3.exists() and out_mp3.stat().st_size > 1000:
                    return
            except Exception as e:
                print(f"TTS retry ({v}) failed: {e}")
        from gtts import gTTS
        gTTS(text=text, lang="hi", slow=False).save(str(out_mp3))

    asyncio.run(_gen())


def get_duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        text=True,
    ).strip()
    return float(out)


def fmt_ass_time(sec: float) -> str:
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def write_karaoke_ass(text: str, total_dur: float, ass_path: Path):
    words = [w.replace("{", "").replace("}", "") for w in text.split()]
    if not words:
        return
    word_dur = total_dur / len(words)
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {WIDTH}
PlayResY: {HEIGHT}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Kara,DejaVu Sans,48,&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,-1,0,0,0,100,100,1,0,1,5,2,8,40,40,140,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    for c_start in range(0, len(words), 4):
        chunk = words[c_start:c_start + 4]
        for active_i in range(len(chunk)):
            t0 = (c_start + active_i) * word_dur
            t1 = min(total_dur, t0 + word_dur)
            styled = [
                (r"{\c&H0000EAFF&}" + w.upper() + r"{\c&H00FFFFFF&}") if j == active_i else w.upper()
                for j, w in enumerate(chunk)
            ]
            lines.append(
                f"Dialogue: 0,{fmt_ass_time(t0)},{fmt_ass_time(t1)},Kara,,0,0,0,,{' '.join(styled)}"
            )
    ass_path.write_text("\n".join(lines), encoding="utf-8")


def render_ai_video(data: dict) -> Path:
    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    clips = []
    film_grade = "eq=contrast=1.08:saturation=1.12:brightness=0.02,unsharp=5:5:0.6:5:5:0.0,noise=alls=4:allf=t+u"

    for i, sc in enumerate(data["scenes"], start=1):
        img_path = TEMP_DIR / f"sc_{i}.jpg"
        raw_hf_mp4 = TEMP_DIR / f"sc_{i}_hf.mp4"
        mp3 = TEMP_DIR / f"sc_{i}.mp3"
        m4a = TEMP_DIR / f"sc_{i}.m4a"
        ass_path = TEMP_DIR / f"sc_{i}.ass"
        clip_mp4 = TEMP_DIR / f"sc_{i}.mp4"

        print(f"Rendering scene {i}/{len(data['scenes'])}...")
        generate_ai_image(sc["image_prompt"], img_path, seed=random.randint(100, 99999))
        make_tts(sc["voice_text"], mp3)
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(mp3),
                "-af", "loudnorm=I=-15:TP=-1.2:LRA=9",
                "-c:a", "aac", "-b:a", "192k", str(m4a),
            ],
            check=True,
        )
        dur = get_duration(m4a)
        frames = max(24, int(dur * FPS))
        write_karaoke_ass(sc["voice_text"], dur, ass_path)

        hf_ok = image_to_video_hf(img_path, sc["image_prompt"], raw_hf_mp4)

        if hf_ok:
            vf_hf = (
                f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,"
                f"crop={WIDTH}:{HEIGHT},fps={FPS},"
                f"{film_grade},ass={ass_path.as_posix()},format=yuv420p"
            )
            subprocess.run(
                [
                    "ffmpeg", "-y",
                    "-stream_loop", "-1", "-i", str(raw_hf_mp4),
                    "-i", str(m4a),
                    "-vf", vf_hf,
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
                    "-c:a", "aac", "-b:a", "192k", "-shortest",
                    str(clip_mp4),
                ],
                check=True,
            )
        else:
            vf = (
                f"scale={WIDTH * 2}:{HEIGHT * 2},"
                f"zoompan=z='min(zoom+0.0012,1.18)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={WIDTH}x{HEIGHT}:fps={FPS},"
                f"{film_grade},ass={ass_path.as_posix()},format=yuv420p"
            )
            subprocess.run(
                [
                    "ffmpeg", "-y", "-i", str(img_path), "-i", str(m4a),
                    "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
                    "-c:a", "aac", "-b:a", "192k", "-shortest",
                    str(clip_mp4),
                ],
                check=True,
            )

        clips.append(clip_mp4)

    valid_clips = [c for c in clips if c.exists() and c.stat().st_size > 5000]
    if not valid_clips:
        raise RuntimeError("Koi bhi valid scene clip nahi bani, FFmpeg concat skipped.")

    concat_txt = TEMP_DIR / "concat.txt"
    concat_txt.write_text(
        "\n".join(f"file '{c.resolve().as_posix()}'" for c in valid_clips),
        encoding="utf-8",
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0",
            "-i", str(concat_txt), "-c", "copy", str(OUT_VIDEO),
        ],
        check=True,
    )
    return OUT_VIDEO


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

    title = (
        f"{data['topic']} #shorts #3d #engineering"[:95]
        if video_type == "short"
        else f"{data['topic']} | 3D Animation Se Samjho"[:95]
    )
    body = {
        "snippet": {
            "title": title,
            "description": f"{data['hook_title']}\n{data['hook_sub']}\n\n{data['outro_line']}\n\n#shorts #3d #engineering",
            "tags": ["shorts", "3d animation", "engineering", "how it works"],
            "categoryId": "27",
        },
        "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False},
    }
    res = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=MediaFileUpload(str(video_path), chunksize=-1, resumable=True),
    ).execute()
    return res["id"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--type", choices=["short", "long"], default="short")
    args = parser.parse_args()

    data = pick_topic()
    video_path = render_ai_video(data)
    vid_id = upload_to_youtube(video_path, data, args.type)
    save_used_topic(data["topic"], data["machine"], args.type)
    print(f"UPLOADED_YOUTUBE: https://youtube.com/shorts/{vid_id}")


if __name__ == "__main__":
    main()