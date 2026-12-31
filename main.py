import argparse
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

HISTORY_FILE = Path("used_topics.json")
KAGGLE_JOB_DIR = Path("kaggle_job")
KAGGLE_BUILD_DIR = Path("kaggle_build")
OUTPUT_DIR = Path("kaggle_out")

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
                "voice_text": "Jet engine ke saamne bada pankha laga hota hai jo tez hawa andar kheenchta hai. Yahi hai step one: Suck.",
                "blender_body": 'add_cutaway_casing()\nadd_blade_ring("FrontFan", radius=1.25, blades=16, y_pos=-1.2, spin_turns=2)\nadd_airflow_arrow(start_y=-2.8, end_y=-0.6)',
            },
            {
                "voice_text": "Phir yeh hawa chhote blades ke beech dabti jaati hai jisse pressure badhta hai. Ise kehte hain Squeeze.",
                "blender_body": 'add_cutaway_casing()\nadd_blade_ring("C1", radius=1.15, blades=14, y_pos=-0.6, spin_turns=2)\nadd_blade_ring("C2", radius=0.92, blades=14, y_pos=0.6, spin_turns=-2)',
            },
            {
                "voice_text": "Aakhir mein garam gas peeche se rocket ki tarah nikalti hai aur plane ko aage dhakelti hai. Yahi hai Blow!",
                "blender_body": 'add_cutaway_casing()\nadd_blade_ring("Turbine", radius=1.1, blades=16, y_pos=0.8, color=(0.98, 0.4, 0.12, 1.0), spin_turns=3)\nadd_airflow_arrow(start_y=-0.5, end_y=2.8, color=(1.0, 0.4, 0.1, 1.0))',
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
    req = urlrequest.Request("https://openrouter.ai/api/v1/models", headers={"Authorization": f"Bearer {api_key}"})
    try:
        with urlrequest.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8")).get("data", [])
        free_ids = [m["id"] for m in data if isinstance(m.get("id"), str) and m["id"].endswith(":free")]
        preferred = [m for m in free_ids if any(k in m.lower() for k in ("gemini", "llama", "qwen", "deepseek", "mistral"))]
        return (preferred + [m for m in free_ids if m not in preferred])[:5]
    except Exception as e:
        print(f"Free model fetch failed: {e}")
        return []


def pick_topic(video_type: str) -> dict:
    history = load_history()
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    blueprint = Path("reference_blueprint.json")
    bp_text = blueprint.read_text(encoding="utf-8") if blueprint.exists() else ""

    if api_key:
        models = get_live_free_models(api_key)
        scene_count = 10
        prompt = (
            f"Generate 1 UNIQUE Hinglish (Roman script ONLY, zero Devanagari) 3D engineering explainer video about how a real machine works. "
            f"Do NOT repeat: {[i.get('machine') for i in history[-80:]]}. "
            f"{bp_text}\n"
            f"Return ONLY valid JSON with keys: category, machine, topic, hook_title, hook_sub, outro_line, "
            f"and scenes (array of EXACTLY {scene_count} objects with 'voice_text' and 'blender_body'). "
            f"In 'blender_body' use ONLY add_cutaway_casing(), add_blade_ring(), add_airflow_arrow(), make_mat(), NO imports."
        )
        for model_id in models:
            payload = json.dumps({"model": model_id, "messages": [{"role": "user", "content": prompt}], "temperature": 0.75}).encode("utf-8")
            req = urlrequest.Request(
                "https://openrouter.ai/api/v1/chat/completions",
                data=payload,
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urlrequest.urlopen(req, timeout=55) as resp:
                    raw = json.loads(resp.read().decode("utf-8"))
                text = raw["choices"][0]["message"]["content"].strip().replace("```json", "").replace("```", "").strip()
                data = json.loads(text)
                if not is_duplicate(data["topic"], data["machine"], history):
                    print(f"TOPIC_READY ({model_id}): {data['topic']}")
                    return data
            except Exception as e:
                print(f"OpenRouter ({model_id}) failed: {e}")

    return random.choice(FALLBACK_TOPICS)


def run_kaggle_render(data: dict) -> Path:
    username = os.environ["KAGGLE_USERNAME"].strip()
    slug = "gk-3d-blender-render"

    if KAGGLE_BUILD_DIR.exists():
        shutil.rmtree(KAGGLE_BUILD_DIR)
    KAGGLE_BUILD_DIR.mkdir(parents=True)

    template = (KAGGLE_JOB_DIR / "render_job.py").read_text(encoding="utf-8")
    payload_str = json.dumps(data, ensure_ascii=False)
    (KAGGLE_BUILD_DIR / "render_job.py").write_text(
        template.replace("__SCENE_DATA_PLACEHOLDER__", payload_str),
        encoding="utf-8",
    )

    metadata = {
        "id": f"{username}/{slug}",
        "title": slug,
        "code_file": "render_job.py",
        "language": "python",
        "kernel_type": "script",
        "is_private": True,
        "enable_gpu": True,
        "enable_tpu": False,
        "enable_internet": True,
    }
    (KAGGLE_BUILD_DIR / "kernel-metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    print("Pushing job to Kaggle GPU...")
    subprocess.run(["kaggle", "kernels", "push", "-p", str(KAGGLE_BUILD_DIR)], check=True)

    kernel_ref = f"{username}/{slug}"
    for attempt in range(36):
        time.sleep(30)
        st = subprocess.check_output(["kaggle", "kernels", "status", kernel_ref], text=True).strip()
        print(f"[{attempt+1}/36] Kaggle status: {st}")
        if "complete" in st.lower():
            break
        if "error" in st.lower() or "cancel" in st.lower():
            raise RuntimeError(f"Kaggle kernel failed: {st}")
    else:
        raise TimeoutError("Kaggle render timed out.")

    if OUTPUT_DIR.exists():
        shutil.rmtree(OUTPUT_DIR)
    OUTPUT_DIR.mkdir(parents=True)
    subprocess.run(["kaggle", "kernels", "output", kernel_ref, "-p", str(OUTPUT_DIR)], check=True)

    video = OUTPUT_DIR / "output.mp4"
    if not video.exists():
        raise FileNotFoundError(f"output.mp4 not found in {OUTPUT_DIR}: {list(OUTPUT_DIR.glob('*'))}")
    return video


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
    res = youtube.videos().insert(part="snippet,status", body=body, media_body=MediaFileUpload(str(video_path), chunksize=-1, resumable=True)).execute()
    return res["id"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--type", choices=["short", "long"], default="short")
    args = parser.parse_args()

    data = pick_topic(args.type)
    video_path = run_kaggle_render(data)
    vid_id = upload_to_youtube(video_path, data, args.type)
    save_used_topic(data["topic"], data["machine"], args.type)
    print(f"UPLOADED_YOUTUBE: https://youtube.com/shorts/{vid_id}")


if __name__ == "__main__":
    main()