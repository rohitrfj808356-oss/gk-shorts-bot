import asyncio
import json
import shutil
import subprocess
from pathlib import Path

WORK_DIR = Path("/kaggle/working")
TEMP_DIR = WORK_DIR / "temp_render"
TEMP_DIR.mkdir(parents=True, exist_ok=True)
OUT_VIDEO = WORK_DIR / "output.mp4"

WIDTH = 1080
HEIGHT = 1920
FPS = 30

# main.py is placeholder ko real AI-generated JSON se replace karega
SCENE_DATA_JSON = r'''__SCENE_DATA_PLACEHOLDER__'''


def ensure_tools():
    if not shutil.which("blender"):
        subprocess.run(["apt-get", "update", "-qq"], check=True)
        subprocess.run(
            ["apt-get", "install", "-y", "-qq", "blender", "ffmpeg", "xvfb", "fonts-dejavu-core"],
            check=True,
        )
    subprocess.run(["pip", "install", "-q", "edge-tts", "gTTS"], check=True)


def make_tts(text: str, voice: str, rate: str, out_mp3: Path):
    import edge_tts

    async def _gen():
        for v in [voice, "hi-IN-SwaraNeural", "en-IN-NeerjaNeural"]:
            try:
                comm = edge_tts.Communicate(text=text, voice=v, rate=rate)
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
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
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
Style: Kara,DejaVu Sans,64,&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,-1,0,0,0,100,100,1,0,1,6,3,8,50,50,200,1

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
            lines.append(f"Dialogue: 0,{fmt_ass_time(t0)},{fmt_ass_time(t1)},Kara,,0,0,0,,{' '.join(styled)}")
    ass_path.write_text("\n".join(lines), encoding="utf-8")


def build_blender_script(blender_body: str, total_frames: int, frames_dir: Path, script_path: Path):
    frame_pattern = (frames_dir / "frame_").resolve().as_posix()
    code = f"""import bpy, math

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
TOTAL_FRAMES = {total_frames}
scene.frame_start = 1
scene.frame_end = TOTAL_FRAMES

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

scene.render.resolution_x = {WIDTH}
scene.render.resolution_y = {HEIGHT}
scene.render.resolution_percentage = 100
scene.render.fps = {FPS}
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
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(math.cos(ang)*radius*0.62, y_pos, math.sin(ang)*radius*0.62))
        b = bpy.context.active_object
        b.scale = (radius*0.42, 0.04, 0.14)
        b.rotation_euler = (0.45, ang, 0)
        b.data.materials.append(mat)
        b.parent = parent
        b.matrix_parent_inverse = parent.matrix_world.inverted()
    parent.rotation_euler = (0, 0, 0)
    parent.keyframe_insert(data_path="rotation_euler", frame=1)
    parent.rotation_euler = (0, spin_turns * 6.28318, 0)
    parent.keyframe_insert(data_path="rotation_euler", frame=TOTAL_FRAMES)

def add_cutaway_casing(radius=1.55, depth=3.2, color=(0.22, 0.30, 0.42, 1.0)):
    bpy.ops.mesh.primitive_torus_add(major_radius=radius, minor_radius=0.14, location=(0, -depth/2, 0), rotation=(1.5708, 0, 0))
    bpy.context.active_object.data.materials.append(make_mat("CasingFront", color))
    bpy.ops.mesh.primitive_torus_add(major_radius=radius*0.85, minor_radius=0.14, location=(0, depth/2, 0), rotation=(1.5708, 0, 0))
    bpy.context.active_object.data.materials.append(make_mat("CasingBack", color))
    for s in range(4):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, -radius*0.85 + s*0.18 - 0.5))
        bar = bpy.context.active_object
        bar.scale = (radius*0.95, depth*0.48, 0.05)
        bar.data.materials.append(make_mat(f"Shell_{{s}}", (0.16, 0.22, 0.32, 1.0)))

def add_airflow_arrow(start_y=-2.6, end_y=2.6, x_pos=0.0, z_pos=0.0, color=(0.15, 0.85, 1.0, 1.0)):
    bpy.ops.mesh.primitive_cone_add(vertices=16, radius1=0.22, depth=0.65, location=(x_pos, start_y, z_pos), rotation=(-1.5708, 0, 0))
    arr = bpy.context.active_object
    arr.data.materials.append(make_mat("Arrow", color))
    arr.location = (x_pos, start_y, z_pos)
    arr.keyframe_insert(data_path="location", frame=1)
    arr.location = (x_pos, end_y, z_pos)
    arr.keyframe_insert(data_path="location", frame=TOTAL_FRAMES)

bpy.ops.object.camera_add(location=(5.8, -5.8, 3.2), rotation=(1.12, 0.0, 0.78))
cam = bpy.context.active_object
scene.camera = cam
cam.location = (6.2, -6.2, 3.4)
cam.keyframe_insert(data_path="location", frame=1)
cam.location = (4.2, -4.6, 2.3)
cam.keyframe_insert(data_path="location", frame=TOTAL_FRAMES)

{blender_body.strip()}

bpy.ops.render.render(animation=True)
"""
    script_path.write_text(code, encoding="utf-8")


def main():
    ensure_tools()
    data = json.loads(SCENE_DATA_JSON)
    clips = []

    for i, sc in enumerate(data["scenes"], start=1):
        mp3 = TEMP_DIR / f"sc_{i}.mp3"
        m4a = TEMP_DIR / f"sc_{i}.m4a"
        frames_dir = TEMP_DIR / f"frames_{i}"
        frames_dir.mkdir(parents=True, exist_ok=True)
        script_py = TEMP_DIR / f"sc_{i}.py"
        b3d_mp4 = TEMP_DIR / f"sc_{i}_b3d.mp4"
        final_clip = TEMP_DIR / f"sc_{i}.mp4"
        ass_path = TEMP_DIR / f"sc_{i}.ass"

        make_tts(sc["voice_text"], "hi-IN-MadhurNeural", "+12%", mp3)
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(mp3), "-af", "loudnorm=I=-15:TP=-1.2:LRA=9",
             "-c:a", "aac", "-b:a", "192k", str(m4a)],
            check=True,
        )
        dur = get_duration(m4a)
        total_frames = max(36, int(dur * FPS))

        build_blender_script(sc["blender_body"], total_frames, frames_dir, script_py)
        cmd = ["blender", "--background", "--python-exit-code", "1", "--python", str(script_py)]
        if shutil.which("xvfb-run"):
            cmd = ["xvfb-run", "-a"] + cmd
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            print("FALLBACK RENDER:", res.stderr[-500:])
            safe_body = 'add_cutaway_casing()\nadd_blade_ring("F", spin_turns=2)\nadd_airflow_arrow()'
            build_blender_script(safe_body, total_frames, frames_dir, script_py)
            subprocess.run(cmd, check=True)

        subprocess.run(
            ["ffmpeg", "-y", "-framerate", str(FPS), "-start_number", "1",
             "-i", str(frames_dir / "frame_%04d.png"),
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", str(b3d_mp4)],
            check=True,
        )
        write_karaoke_ass(sc["voice_text"], dur, ass_path)
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(b3d_mp4), "-i", str(m4a),
             "-vf", f"ass={ass_path.as_posix()},format=yuv420p",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
             "-c:a", "aac", "-b:a", "192k", "-shortest", str(final_clip)],
            check=True,
        )
        clips.append(final_clip)

    concat_txt = TEMP_DIR / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{c.as_posix()}'" for c in clips), encoding="utf-8")
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(OUT_VIDEO)],
        check=True,
    )
    print("KAGGLE_RENDER_DONE:", OUT_VIDEO)


if __name__ == "__main__":
    main()