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
FPS = 24

# Built-in high-detail 3D fallback topic (agar OpenRouter down ho ya key missing ho)
TOPICS = [
    {
        "category": "3D ENGINEERING",
        "machine": "jet_engine",
        "topic": "Jet Engine Kaise Kaam Karta Hai",
        "hook_title": "Aag Aur Hawa Se Rocket Speed!",
        "hook_sub": "Suck, Squeeze, Bang, Blow!",
        "outro_line": "Aur iska poora secret sirf 4 steps mein tha!",
        "scenes": [
            {
                "voice_text": "Jet engine ke saamne bada pankha laga hota hai jo tez hawa andar kheenchta hai. Yahi hai step one: Suck.",
                "blender_body": """
add_cutaway_casing(radius=1.55, depth=3.2, color=(0.20, 0.28, 0.40, 1.0))
add_blade_ring("FrontFan", radius=1.25, blades=16, y_pos=-1.2, color=(0.95, 0.65, 0.15, 1.0), spin_turns=2)
add_airflow_arrow(start_y=-2.8, end_y=-0.6, x_pos=0.0, z_pos=0.25, color=(0.15, 0.85, 1.0, 1.0))
add_airflow_arrow(start_y=-2.6, end_y=-0.4, x_pos=0.5, z_pos=-0.25, color=(0.15, 0.85, 1.0, 1.0))
""",
            },
            {
                "voice_text": "Phir yeh hawa chhote blades ke beech dabti jaati hai jisse pressure aur garmi dono badh jaate hain. Ise kehte hain Squeeze.",
                "blender_body": """
add_cutaway_casing(radius=1.50, depth=3.4, color=(0.22, 0.30, 0.42, 1.0))
add_blade_ring("Comp1", radius=1.18, blades=14, y_pos=-0.9, color=(0.95, 0.58, 0.12, 1.0), spin_turns=2)
add_blade_ring("Comp2", radius=1.02, blades=14, y_pos=0.0, color=(0.98, 0.48, 0.10, 1.0), spin_turns=-2)
add_blade_ring("Comp3", radius=0.86, blades=14, y_pos=0.9, color=(1.0, 0.38, 0.08, 1.0), spin_turns=3)
""",
            },
            {
                "voice_text": "Us garam hawa mein fuel daal kar chingaari lagai jaati hai, aur hota hai zabardast dhamaka: Bang!",
                "blender_body": """
add_cutaway_casing(radius=1.55, depth=3.2, color=(0.18, 0.22, 0.32, 1.0))
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.85, location=(0, 0, 0))
flame = bpy.context.active_object
flame.data.materials.append(make_mat("Flame", (1.0, 0.28, 0.05, 1.0)))
flame.scale = (0.65, 0.8, 0.65)
flame.keyframe_insert(data_path="scale", frame=1)
flame.scale = (1.25, 1.6, 1.25)
flame.keyframe_insert(data_path="scale", frame=int(TOTAL_FRAMES * 0.5))
flame.scale = (0.9, 1.1, 0.9)
flame.keyframe_insert(data_path="scale", frame=TOTAL_FRAMES)
add_airflow_arrow(start_y=-2.0, end_y=2.2, x_pos=0.0, z_pos=0.0, color=(1.0, 0.78, 0.12, 1.0))
""",
            },
            {
                "voice_text": "Aakhir mein garam gas peeche se rocket ki tarah nikalti hai aur plane ko aage dhakelti hai. Yahi hai Blow!",
                "blender_body": """
add_cutaway_casing(radius=1.55, depth=3.2, color=(0.20, 0.28, 0.40, 1.0))
add_blade_ring("Turbine", radius=1.15, blades=16, y_pos=0.9, color=(0.98, 0.40, 0.12, 1.0), spin_turns=3)
add_airflow_arrow(start_y=-0.2, end_y=2.8, x_pos=0.0, z_pos=0.15, color=(1.0, 0.35, 0.10, 1.0))
add_airflow_arrow(start_y=-0.4, end_y=2.6, x_pos=-0.4, z_pos=-0.15, color=(1.0, 0.65, 0.10, 1.0))
""",
            },
            {
                "voice_text": "Toh ab jab bhi plane udte dekho, bas 4 shabd yaad rakhna: Suck, Squeeze, Bang, Blow!",
                "blender_body": """
add_cutaway_casing(radius=1.55, depth=3.4, color=(0.20, 0.30, 0.45, 1.0))
add_blade_ring("Front", radius=1.22, blades=16, y_pos=-1.1, color=(0.15, 0.85, 0.85, 1.0), spin_turns=2)
add_blade_ring("Rear", radius=1.05, blades=14, y_pos=1.1, color=(0.95, 0.75, 0.12, 1.0), spin_turns=-2)
add_airflow_arrow(start_y=-2.6, end_y=2.6, x_pos=0.0, z_pos=0.0, color=(0.15, 0.95, 0.75, 1.0))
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


# ---------- OPENROUTER LIVE :FREE MODEL DISCOVERY + SCRIPT/BPY GENERATOR ----------

def get_live_free_models(api_key: str) -> list[str]:
    """OpenRouter se currently active :free models fetch karta hai."""
    req = urlrequest.Request(
        "https://openrouter.ai/api/v1/models",
        headers={"Authorization": f"Bearer {api_key}"},
    )
    try:
        with urlrequest.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8")).get("data", [])
        free_ids = [
            m["id"] for m in data
            if isinstance(m.get("id"), str) and m["id"].endswith(":free")
        ]
        preferred = [m for m in free_ids if any(k in m.lower() for k in ("gemini", "llama", "qwen", "deepseek", "mistral"))]
        others = [m for m in free_ids if m not in preferred]
        return (preferred + others)[:5]
    except Exception as e:
        print(f"Could not fetch live free models: {e}")
        return []


def generate_ai_topic(video_type: str, history: list) -> dict | None:
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        print("OPENROUTER_API_KEY missing, using built-in 3D fallback.")
        return None

    env_model = os.getenv("OPENROUTER_MODEL", "").strip()
    models = ([env_model] if env_model else []) + get_live_free_models(api_key)
    if not models:
        print("No live free OpenRouter models found, using built-in 3D fallback.")
        return None

    blocked_machines = list({i.get("machine", "") for i in history[-120:] if i.get("machine")})
    blocked_topics = [i.get("topic", "") for i in history[-120:] if i.get("topic")]

    scene_count = 8 if video_type == "long" else 5
    prompt = (
        f"Generate 1 UNIQUE Hinglish (Roman script ONLY, ZERO Devanagari) 3D engineering explainer video "
        f"about how a real machine works. Tone: energetic friendly dost, short punchy sentences. "
        f"DO NOT repeat these machines: {blocked_machines}. "
        f"DO NOT repeat these topics: {blocked_topics}. "
        f"Return ONLY valid JSON with exact keys: category, machine (single lowercase noun), topic, hook_title, hook_sub, outro_line, "
        f"and scenes (array of EXACTLY {scene_count} objects).\n"
        f"Each scene object MUST have:\n"
        f"1) 'voice_text': punchy 1-2 sentence Hinglish narration (no emojis).\n"
        f"2) 'blender_body': valid Blender Python (`bpy`) code creating a HIGH-DETAIL 3D cutaway engineering scene. ALWAYS use the pre-defined helpers:\n"
        f"   - `add_cutaway_casing(radius=1.55, depth=3.2, color=(r,g,b,1))` for outer cutaway housing\n"
        f"   - `add_blade_ring(name, radius=1.2, blades=14, y_pos=0.0, color=(r,g,b,1), spin_turns=2)` for spinning rotors/turbines/gears\n"
        f"   - `add_airflow_arrow(start_y=-2.6, end_y=2.6, x_pos=0.0, z_pos=0.0, color=(r,g,b,1))` for moving air/fuel/force arrows\n"
        f"   - `make_mat(name, (r,g,b,1))` for extra primitive materials\n"
        f"   Combine 2-4 helpers with glowing accent primitives (orange/red heat spheres, cyan cool air arrows, gold metallic rings). "
        f"Keyframe from frame 1 to `TOTAL_FRAMES` (already defined). NO imports, NO camera/render setup, NO image_settings/file_format lines, NO external files."
    )

    url = "https://openrouter.ai/api/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    for attempt, model_id in enumerate(models, start=1):
        payload = json.dumps({
            "model": model_id,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.75,
        }).encode("utf-8")
        req = urlrequest.Request(url, data=payload, headers=headers, method="POST")
        try:
            with urlrequest.urlopen(req, timeout=55) as resp:
                raw = json.loads(resp.read().decode("utf-8"))
            text = raw["choices"][0]["message"]["content"].strip()
            text = text.replace("```json", "").replace("```", "").strip()
            data = json.loads(text)

            required = {"category", "machine", "topic", "hook_title", "hook_sub", "outro_line", "scenes"}
            if required.issubset(data.keys()) and len(data["scenes"]) >= 3 and not is_duplicate(data["topic"], data["machine"], history):
                print(f"OPENROUTER_BLENDER_TOPIC ({video_type}) via {model_id}: {data['topic']} [{data['machine']}]")
                return data
            print(f"Duplicate/invalid JSON from {model_id}, trying next model...")
        except Exception as e:
            print(f"OpenRouter attempt {attempt} ({model_id}) failed: {e}")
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


# ---------- HIGH-DETAIL HEADLESS BLENDER RENDERER (PNG SEQUENCE + FFMPEG) ----------

def build_blender_script(blender_body: str, total_frames: int, frames_dir: Path, script_path: Path):
    frame_pattern = (frames_dir / "frame_").resolve().as_posix()
    code = f"""import bpy
import math

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
TOTAL_FRAMES = {total_frames}
scene.frame_start = 1
scene.frame_end = TOTAL_FRAMES

# High-Detail Toon / Cel-Shaded Look (Fast on GitHub CPU)
scene.render.engine = 'BLENDER_WORKBENCH'
scene.display.shading.light = 'STUDIO'
scene.display.shading.color_type = 'MATERIAL'
scene.display.shading.show_object_outline = True
scene.display.shading.object_outline_color = (0.01, 0.01, 0.01)
scene.display.shading.show_cavity = True
scene.display.shading.cavity_type = 'BOTH'
scene.display.shading.cavity_ridge_factor = 1.6
scene.display.shading.cavity_valley_factor = 1.2
scene.display.shading.show_specular_highlight = True
scene.display.shading.show_shadows = True
scene.display.shading.shadow_intensity = 0.6

scene.render.resolution_x = {WIDTH}
scene.render.resolution_y = {HEIGHT}
scene.render.resolution_percentage = 100
scene.render.fps = {FPS}

# Version-proof PNG sequence output (no FFMPEG enum error)
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGB'
scene.render.use_file_extension = True
scene.render.filepath = r"{frame_pattern}"

world = bpy.data.worlds.new("World")
scene.world = world
world.color = (0.07, 0.13, 0.22)

def make_mat(name, rgba):
    m = bpy.data.materials.new(name)
    m.diffuse_color = rgba
    return m

def add_blade_ring(name, radius=1.2, blades=14, y_pos=0.0, color=(0.95, 0.65, 0.15, 1.0), spin_turns=2):
    parent = bpy.data.objects.new(name, None)
    scene.collection.objects.link(parent)
    parent.location = (0, y_pos, 0)
    mat = make_mat(name + "_mat", color)
    hub_mat = make_mat(name + "_hub", (0.25, 0.28, 0.35, 1.0))

    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=radius*0.28, depth=0.32, location=(0, y_pos, 0), rotation=(1.5708, 0, 0))
    hub = bpy.context.active_object
    hub.data.materials.append(hub_mat)
    hub.parent = parent
    hub.matrix_parent_inverse = parent.matrix_world.inverted()

    for i in range(blades):
        ang = (2 * math.pi / blades) * i
        bx = math.cos(ang) * (radius * 0.62)
        bz = math.sin(ang) * (radius * 0.62)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(bx, y_pos, bz))
        b = bpy.context.active_object
        b.scale = (radius * 0.42, 0.04, 0.14)
        b.rotation_euler = (0.45, ang, 0)
        b.data.materials.append(mat)
        b.parent = parent
        b.matrix_parent_inverse = parent.matrix_world.inverted()

    parent.rotation_euler = (0, 0, 0)
    parent.keyframe_insert(data_path="rotation_euler", frame=1)
    parent.rotation_euler = (0, spin_turns * 6.28318, 0)
    parent.keyframe_insert(data_path="rotation_euler", frame=TOTAL_FRAMES)
    return parent

def add_cutaway_casing(radius=1.55, depth=3.2, color=(0.22, 0.30, 0.42, 1.0)):
    bpy.ops.mesh.primitive_torus_add(major_radius=radius, minor_radius=0.14, location=(0, -depth/2, 0), rotation=(1.5708, 0, 0))
    r1 = bpy.context.active_object
    r1.data.materials.append(make_mat("CasingFront", color))
    bpy.ops.mesh.primitive_torus_add(major_radius=radius*0.85, minor_radius=0.14, location=(0, depth/2, 0), rotation=(1.5708, 0, 0))
    r2 = bpy.context.active_object
    r2.data.materials.append(make_mat("CasingBack", color))
    for s in range(4):
        z = -radius * 0.85 + s * 0.18
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, z - 0.5))
        bar = bpy.context.active_object
        bar.scale = (radius * 0.95, depth * 0.48, 0.05)
        bar.data.materials.append(make_mat(f"Shell_{{s}}", (0.16, 0.22, 0.32, 1.0)))

def add_airflow_arrow(start_y=-2.6, end_y=2.6, x_pos=0.0, z_pos=0.0, color=(0.15, 0.85, 1.0, 1.0)):
    bpy.ops.mesh.primitive_cone_add(vertices=16, radius1=0.22, depth=0.65, location=(x_pos, start_y, z_pos), rotation=(-1.5708, 0, 0))
    arr = bpy.context.active_object
    arr.data.materials.append(make_mat("Arrow", color))
    arr.location = (x_pos, start_y, z_pos)
    arr.keyframe_insert(data_path="location", frame=1)
    arr.location = (x_pos, end_y, z_pos)
    arr.keyframe_insert(data_path="location", frame=TOTAL_FRAMES)
    return arr

# Dynamic Camera Rig (Smooth wide-to-closeup push)
bpy.ops.object.camera_add(location=(5.8, -5.8, 3.2), rotation=(1.12, 0.0, 0.78))
cam = bpy.context.active_object
scene.camera = cam
cam.location = (6.2, -6.2, 3.4)
cam.keyframe_insert(data_path="location", frame=1)
cam.location = (4.2, -4.6, 2.3)
cam.keyframe_insert(data_path="location", frame=TOTAL_FRAMES)

# Scene objects from AI
{blender_body.strip()}

bpy.ops.render.render(animation=True)
"""
    script_path.write_text(code, encoding="utf-8")


def render_blender_clip(blender_body: str, total_frames: int, out_mp4: Path):
    script_path = out_mp4.with_suffix(".py")
    frames_dir = out_mp4.parent / f"frames_{out_mp4.stem}"
    if frames_dir.exists():
        shutil.rmtree(frames_dir, ignore_errors=True)
    frames_dir.mkdir(parents=True, exist_ok=True)

    build_blender_script(blender_body, total_frames, frames_dir, script_path)

    def _run():
        cmd = [
            "blender", "--background",
            "--python-exit-code", "1",
            "--python", str(script_path),
        ]
        if shutil.which("xvfb-run"):
            cmd = ["xvfb-run", "-a"] + cmd

        res = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
        if res.stdout:
            print("BLENDER_STDOUT_TAIL:", res.stdout[-800:])
        if res.stderr:
            print("BLENDER_STDERR_TAIL:", res.stderr[-800:])
        if res.returncode != 0:
            raise RuntimeError(f"Blender failed with exit code {res.returncode}")

    try:
        _run()
    except Exception as e:
        print(f"Blender AI code failed ({e}), using high-detail 3D fallback...")
        shutil.rmtree(frames_dir, ignore_errors=True)
        frames_dir.mkdir(parents=True, exist_ok=True)
        safe_body = """
add_cutaway_casing(radius=1.55, depth=3.2, color=(0.20, 0.30, 0.42, 1.0))
add_blade_ring("FallbackFront", radius=1.22, blades=16, y_pos=-0.9, color=(0.12, 0.85, 0.78, 1.0), spin_turns=2)
add_blade_ring("FallbackRear", radius=1.05, blades=14, y_pos=0.9, color=(0.98, 0.58, 0.12, 1.0), spin_turns=-2)
add_airflow_arrow(start_y=-2.6, end_y=2.6, x_pos=0.0, z_pos=0.0, color=(1.0, 0.82, 0.15, 1.0))
"""
        build_blender_script(safe_body, total_frames, frames_dir, script_path)
        _run()

    png_files = sorted(frames_dir.glob("frame_*.png"))
    if not png_files:
        print("FRAMES_DIR_CONTENTS:", list(frames_dir.glob("*")))
        raise FileNotFoundError(f"No PNG frames rendered in {frames_dir}")

    # Stitch PNG sequence into MP4 using FFmpeg
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-framerate", str(FPS),
            "-start_number", "1",
            "-i", str(frames_dir / "frame_%04d.png"),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
            "-pix_fmt", "yuv420p",
            str(out_mp4),
        ],
        check=True,
    )
    shutil.rmtree(frames_dir, ignore_errors=True)


# ---------- TTS + WORD-BY-WORD YELLOW KARAOKE CAPTIONS ----------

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


def write_karaoke_ass(text: str, total_dur: float, ass_path: Path):
    """Top-center bold white captions jisme bolne wala word YELLOW highlight hota hai."""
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
Style: Kara,DejaVu Sans,44,&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,-1,0,0,0,100,100,1,0,1,5,2,8,35,35,140,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    chunk_size = 4
    for c_start in range(0, len(words), chunk_size):
        chunk = words[c_start:c_start + chunk_size]
        for active_i in range(len(chunk)):
            t0 = (c_start + active_i) * word_dur
            t1 = min(total_dur, t0 + word_dur)
            styled = []
            for j, w in enumerate(chunk):
                if j == active_i:
                    styled.append(r"{\c&H0000EAFF&}" + w.upper() + r"{\c&H00FFFFFF&}")
                else:
                    styled.append(w.upper())
            lines.append(f"Dialogue: 0,{fmt_ass_time(t0)},{fmt_ass_time(t1)},Kara,,0,0,0,,{' '.join(styled)}")
    ass_path.write_text("\n".join(lines), encoding="utf-8")


def mux_scene(blender_mp4: Path, audio_m4a: Path, text: str, out_clip: Path):
    dur = get_duration(audio_m4a)
    ass_path = out_clip.with_suffix(".ass")
    write_karaoke_ass(text, dur, ass_path)
    ass_rel = ass_path.as_posix()
    fade_out_st = max(0.1, dur - 0.2)

    vf = (
        f"fade=t=in:st=0:d=0.18,fade=t=out:st={fade_out_st:.2f}:d=0.20,"
        f"ass={ass_rel},"
        f"format=yuv420p"
    )
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", str(blender_mp4),
            "-i", str(audio_m4a),
            "-vf", vf,
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
            "-c:a", "aac", "-b:a", "192k",
            "-shortest", str(out_clip),
        ],
        check=True,
    )


def render_video(data: dict, video_type: str) -> Path:
    voice = "hi-IN-MadhurNeural"
    rate = "+10%" if video_type == "long" else "+15%"
    print(f"Rendering BLENDER 3D [{video_type.upper()}]: {data['topic']} | Voice: {voice} | Rate: {rate}")

    clips = []
    for i, sc in enumerate(data["scenes"], start=1):
        raw_mp3 = TEMP_DIR / f"sc_{i}_raw.mp3"
        clean_m4a = TEMP_DIR / f"sc_{i}.m4a"
        b3d_mp4 = TEMP_DIR / f"sc_{i}_b3d.mp4"
        final_clip = TEMP_DIR / f"sc_{i}.mp4"

        asyncio.run(make_tts(sc["voice_text"], voice, rate, raw_mp3))
        clean_audio(raw_mp3, clean_m4a)
        dur = get_duration(clean_m4a)
        total_frames = max(36, int(dur * FPS))

        render_blender_clip(sc["blender_body"], total_frames, b3d_mp4)
        mux_scene(b3d_mp4, clean_m4a, sc["voice_text"], final_clip)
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
    print(f"FINAL_BLENDER_VIDEO_READY: {out_mp4}")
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
        title = f"{data['topic']} #shorts #3d #engineering"[:95]
        tags = ["shorts", "3d animation", "blender", "engineering", "how it works", "hindi science"]
        url_prefix = "https://youtube.com/shorts/"
    else:
        title = f"{data['topic']} | 3D Animation Se Samjho"[:95]
        tags = ["engineering explainer", "3d animation", "how things work hindi", "science"]
        url_prefix = "https://youtu.be/"

    description = (
        f"{data['hook_title']}\n"
        f"{data['hook_sub']}\n\n"
        f"{data['outro_line']}\n\n"
        f"#shorts #3d #engineering #science #howitworks #india"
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
    send_telegram(f"New BLENDER 3D {args.type.upper()} Uploaded!\nTopic: {data['topic']}\n{link}")
    cleanup()


if __name__ == "__main__":
    main()