#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


REPO_URL = "https://github.com/harry0703/MoneyPrinterTurbo.git"
PROFILE_PATH = Path(
    os.environ.get(
        "MPT_FINANCE_PROFILE",
        Path.home() / ".config/moneyprinter-finance-video/profile.json",
    )
)
WIDTH = 1920
HEIGHT = 1080
FPS = 30


def die(message: str, code: int = 1) -> None:
    print(f"error: {message}", file=sys.stderr)
    raise SystemExit(code)


def run(cmd: list[str], cwd: Path | None = None, check: bool = True) -> subprocess.CompletedProcess:
    print("$ " + " ".join(cmd))
    return subprocess.run(cmd, cwd=cwd, check=check)


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.expanduser().read_text(encoding="utf-8"))


def write_json(path: Path, data: dict[str, Any]) -> None:
    path = path.expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_profile(path: Path = PROFILE_PATH) -> dict[str, Any]:
    if not path.expanduser().exists():
        return {}
    return load_json(path)


def abs_or_empty(value: str | None) -> str:
    if not value:
        return ""
    return str(Path(value).expanduser().resolve())


def mpt_python(mpt_dir: Path) -> Path:
    candidates = [
        mpt_dir / ".venv/bin/python",
        mpt_dir / ".venv/Scripts/python.exe",
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return Path(sys.executable)


def check_url(url: str, timeout: float = 2.0) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            return 200 <= response.status < 500
    except Exception:
        return False


def request_json(method: str, url: str, body: dict[str, Any] | None = None, timeout: int = 30) -> dict[str, Any]:
    payload = None
    headers = {"Content-Type": "application/json"}
    if body is not None:
        payload = json.dumps(body, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(url, data=payload, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        die(f"{method} {url} failed: HTTP {exc.code}: {detail}")


def set_toml_array(text: str, key: str, values: list[str]) -> str:
    encoded = ", ".join(json.dumps(v, ensure_ascii=False) for v in values if v)
    line = f"{key} = [{encoded}]"
    pattern = re.compile(rf"^{re.escape(key)}\s*=\s*\[[^\n]*\]", re.MULTILINE)
    if pattern.search(text):
        return pattern.sub(line, text, count=1)
    return text.rstrip() + "\n" + line + "\n"


def set_toml_string(text: str, key: str, value: str) -> str:
    line = f'{key} = "{value}"'
    pattern = re.compile(rf"^{re.escape(key)}\s*=\s*\"[^\n]*\"", re.MULTILINE)
    if pattern.search(text):
        return pattern.sub(line, text, count=1)
    return text.rstrip() + "\n" + line + "\n"


def config_has_key(config_file: Path, key: str) -> bool:
    if not config_file.exists():
        return False
    match = re.search(rf"^{re.escape(key)}\s*=\s*\[([^\]]*)\]", config_file.read_text(encoding="utf-8"), re.MULTILINE)
    return bool(match and match.group(1).strip())


def cmd_init_profile(args: argparse.Namespace) -> None:
    profile = {} if args.force else load_profile(args.profile)
    if args.channel_name:
        profile["channel_name"] = args.channel_name
    if args.language:
        profile["language"] = args.language
    if args.logo is not None:
        profile["logo_path"] = abs_or_empty(args.logo)
    if args.bgm is not None:
        profile["bgm_path"] = abs_or_empty(args.bgm)
    if args.voice_name:
        profile["voice_name"] = args.voice_name
    if args.material_source:
        profile["material_source"] = args.material_source
    if args.mpt_dir:
        profile["mpt_dir"] = abs_or_empty(args.mpt_dir)

    profile.setdefault("channel_name", "Your Finance Channel")
    profile.setdefault("language", "zh-CN")
    profile.setdefault("logo_path", "")
    profile.setdefault("bgm_path", "")
    profile.setdefault("voice_name", "zh-CN-XiaoxiaoNeural-Female")
    profile.setdefault("material_source", "pexels")
    write_json(args.profile, profile)
    print(args.profile.expanduser())


def cmd_show_profile(args: argparse.Namespace) -> None:
    profile = load_profile(args.profile)
    if not profile:
        die(f"profile not found: {args.profile}")
    print(json.dumps(profile, ensure_ascii=False, indent=2))


def cmd_bootstrap(args: argparse.Namespace) -> None:
    workspace = Path(args.workspace).expanduser().resolve()
    if not workspace.exists():
        run(["git", "clone", args.repo, str(workspace)])
    else:
        print(f"Using existing MoneyPrinterTurbo checkout: {workspace}")

    config_file = workspace / "config.toml"
    example = workspace / "config.example.toml"
    if not config_file.exists() and example.exists():
        shutil.copyfile(example, config_file)
        print(f"Created {config_file} from config.example.toml")

    if not (workspace / ".venv").exists():
        if shutil.which("uv"):
            result = run(["uv", "sync", "--frozen"], cwd=workspace, check=False)
            if result.returncode != 0:
                run(["uv", "sync"], cwd=workspace)
        else:
            run([sys.executable, "-m", "venv", ".venv"], cwd=workspace)
            pip = workspace / ".venv/bin/pip"
            if not pip.exists():
                pip = workspace / ".venv/Scripts/pip.exe"
            requirements = workspace / "requirements.txt"
            if requirements.exists():
                run([str(pip), "install", "-r", str(requirements)], cwd=workspace)
            else:
                die("uv is not installed and requirements.txt was not found")

    if args.start_api:
        log_dir = workspace / "logs"
        log_dir.mkdir(exist_ok=True)
        log_file = log_dir / "api.log"
        pid_file = log_dir / "api.pid"
        if pid_file.exists() and check_url(args.endpoint.rstrip("/") + "/docs"):
            print(f"API already appears to be running: {args.endpoint}/docs")
        else:
            env = os.environ.copy()
            env["PYTHONPATH"] = str(workspace) + os.pathsep + env.get("PYTHONPATH", "")
            with log_file.open("ab") as log:
                proc = subprocess.Popen(
                    [str(mpt_python(workspace)), "main.py"],
                    cwd=workspace,
                    env=env,
                    stdout=log,
                    stderr=log,
                    start_new_session=True,
                )
            pid_file.write_text(str(proc.pid), encoding="utf-8")
            for _ in range(30):
                if check_url(args.endpoint.rstrip("/") + "/docs"):
                    break
                time.sleep(1)
            print(f"API pid: {proc.pid}; docs: {args.endpoint.rstrip('/')}/docs; log: {log_file}")

    if args.write_profile:
        profile = load_profile(args.profile)
        profile["mpt_dir"] = str(workspace)
        write_json(args.profile, profile)


def cmd_configure_keys(args: argparse.Namespace) -> None:
    mpt_dir = Path(args.mpt_dir or load_profile(args.profile).get("mpt_dir", "")).expanduser()
    if not mpt_dir:
        die("provide --mpt-dir or save mpt_dir in the profile")
    config_file = mpt_dir / "config.toml"
    if not config_file.exists():
        example = mpt_dir / "config.example.toml"
        if example.exists():
            shutil.copyfile(example, config_file)
        else:
            die(f"config.toml not found: {config_file}")

    pexels_key = args.pexels_key or os.environ.get("PEXELS_API_KEY", "")
    pixabay_key = args.pixabay_key or os.environ.get("PIXABAY_API_KEY", "")
    text = config_file.read_text(encoding="utf-8")
    if pexels_key:
        text = set_toml_array(text, "pexels_api_keys", [pexels_key])
    if pixabay_key:
        text = set_toml_array(text, "pixabay_api_keys", [pixabay_key])
    if args.video_source:
        text = set_toml_string(text, "video_source", args.video_source)
    config_file.write_text(text, encoding="utf-8")
    print(f"Updated {config_file}")
    if not pexels_key and not pixabay_key:
        print("No key was provided. Add PEXELS_API_KEY/PIXABAY_API_KEY or use MoneyPrinterTurbo WebUI settings.")


def default_spec(topic: str, profile: dict[str, Any]) -> dict[str, Any]:
    channel = profile.get("channel_name", "Your Finance Channel")
    return {
        "topic": topic,
        "video": {
            "aspect": "16:9",
            "language": profile.get("language", "zh-CN"),
            "source": profile.get("material_source", "pexels"),
            "clip_duration": 5,
            "voice_name": profile.get("voice_name", "zh-CN-XiaoxiaoNeural-Female"),
        },
        "script": (
            "Replace this with the final voiceover script. Start with a sharp audience question, "
            f"then say welcome to {channel}. Keep the outro as a conclusion, not a next-episode preview."
        ),
        "search_terms": ["luxury consumption", "premium hotel", "electric vehicle", "finance chart"],
        "chapters": [
            {"title": "前言", "start": 0.0, "end": 17.0},
            {"title": "高奢降温", "start": 17.0, "end": 47.0},
            {"title": "预期重算", "start": 47.0, "end": 80.0},
            {"title": "汽车迁移", "start": 80.0, "end": 105.0},
            {"title": "消费觉醒", "start": 105.0, "end": None},
        ],
        "captions": [
            {
                "start": 0.25,
                "end": 3.35,
                "zh": "有钱人不再为面子买单",
                "en": "The wealthy are no longer paying for status",
            }
        ],
        "cover": {
            "duration": 5.0,
            "background_image": "",
            "tagline": "高净值转向",
            "title": "有钱人",
            "emphasis": "不买面子了？",
            "judgment": "消费降级？还是消费觉醒！",
            "metrics": [
                {"label": "标签失灵", "value": "安全边界"},
                {"label": "真实体验", "value": "价值回归"},
                {"label": "确定性", "value": "长期值得"},
            ],
        },
        "outro": {
            "mode": "overlay_tail",
            "duration": 9.0,
            "background_image": "",
            "headline": "结论不是消费降级",
            "main": "而是消费觉醒",
            "support": "高净值消费正在从标签溢价，回到真实价值、确定性和长期体验",
            "cards": [
                {"title": "不再买面子", "subtitle": "品牌光环弱化，真实获得感变重要"},
                {"title": "更看确定性", "subtitle": "服务稳定、补能便利、时间被节省"},
                {"title": "价值能复利", "subtitle": "贵不再是理由，长期值得才是答案"},
            ],
            "cta": "认同这个判断，欢迎关注",
            "footer": "看懂消费与产业趋势",
        },
        "visual_overrides": [
            {
                "kind": "value_panel",
                "start": 93.0,
                "duration": 12.0,
                "title": "汽车消费的迁移",
                "subtitle": "豪华车从品牌光环转向技术体验与补能确定性",
                "primary_label": "换电",
                "panel_title": "价值锚点",
                "panel_subtitle": "产品体验 + 智能化 + 确定性",
                "metrics": [
                    {"label": "体验", "value": "空间 / 智能座舱"},
                    {"label": "效率", "value": "补能网络"},
                    {"label": "确定性", "value": "长期价值"},
                ],
            }
        ],
    }


def cmd_spec_template(args: argparse.Namespace) -> None:
    profile = load_profile(args.profile)
    spec = default_spec(args.topic, profile)
    output = Path(args.output).expanduser()
    write_json(output, spec)
    print(output)


def cmd_submit(args: argparse.Namespace) -> None:
    spec = load_json(Path(args.spec))
    profile = load_profile(args.profile)
    mpt_dir = Path(args.mpt_dir or profile.get("mpt_dir", "")).expanduser()
    if not mpt_dir:
        die("provide --mpt-dir or save mpt_dir in the profile")
    source = spec.get("video", {}).get("source") or profile.get("material_source", "pexels")
    config_file = mpt_dir / "config.toml"
    if source in {"pexels", "pixabay"} and not args.allow_missing_keys:
        key_name = "pexels_api_keys" if source == "pexels" else "pixabay_api_keys"
        if not config_has_key(config_file, key_name):
            die(f"{source} selected but {key_name} is empty in {config_file}. Run configure-keys or fill it in WebUI.")

    endpoint = args.endpoint.rstrip("/")
    payload = {
        "video_subject": spec.get("topic", ""),
        "video_script": spec.get("script", ""),
        "video_terms": spec.get("search_terms", []),
        "video_aspect": "16:9",
        "video_source": source,
        "video_clip_duration": spec.get("video", {}).get("clip_duration", 5),
        "video_count": 1,
        "video_language": spec.get("video", {}).get("language", profile.get("language", "zh-CN")),
        "voice_name": spec.get("video", {}).get("voice_name", profile.get("voice_name", "")),
        "bgm_type": "",
        "subtitle_enabled": False,
        "font_name": "STHeitiMedium.ttc",
        "text_fore_color": "#FFFFFF",
        "text_background_color": False,
        "stroke_color": "#000000",
        "stroke_width": 1.5,
    }
    response = request_json("POST", f"{endpoint}/api/v1/videos", payload)
    task_id = response.get("data", {}).get("task_id")
    if not task_id:
        die(f"task_id not found in response: {response}")
    print(f"task_id: {task_id}")

    while True:
        state = request_json("GET", f"{endpoint}/api/v1/tasks/{task_id}", timeout=10).get("data", {})
        progress = state.get("progress")
        print(f"progress: {progress}, state: {state.get('state')}")
        if state.get("state") == -1:
            die(f"MoneyPrinterTurbo task failed: {json.dumps(state, ensure_ascii=False)}")
        videos = state.get("videos") or []
        if videos:
            print(json.dumps({"task_id": task_id, "videos": videos, "state": state}, ensure_ascii=False, indent=2))
            return
        time.sleep(args.poll_interval)


def resolve_input_video(input_value: str, mpt_dir: Path, download_dir: Path) -> Path:
    if input_value.startswith(("http://", "https://")):
        match = re.search(r"/tasks/([^/?#]+)/(.*)$", input_value)
        if match:
            candidate = mpt_dir / "storage/tasks" / match.group(1) / match.group(2)
            if candidate.exists():
                return candidate
        download_dir.mkdir(parents=True, exist_ok=True)
        target = download_dir / Path(input_value.split("?")[0]).name
        urllib.request.urlretrieve(input_value, target)
        return target
    return Path(input_value).expanduser().resolve()


def import_video_libs() -> dict[str, Any]:
    try:
        from moviepy import (  # type: ignore
            AudioFileClip,
            CompositeVideoClip,
            ImageClip,
            VideoClip,
            VideoFileClip,
            concatenate_videoclips,
        )
    except Exception:
        from moviepy.editor import (  # type: ignore
            AudioFileClip,
            CompositeVideoClip,
            ImageClip,
            VideoClip,
            VideoFileClip,
            concatenate_videoclips,
        )
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    import numpy as np

    return locals()


def font_path(preferred: str = "zh") -> str:
    zh = [
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
    ]
    en = [
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for item in (zh if preferred == "zh" else en):
        if Path(item).exists():
            return item
    return zh[0]


def pil_helpers():
    libs = import_video_libs()
    return libs["Image"], libs["ImageDraw"], libs["ImageFilter"], libs["ImageFont"], libs["np"]


def load_font(size: int, preferred: str = "zh"):
    _, _, _, ImageFont, _ = pil_helpers()
    try:
        return ImageFont.truetype(font_path(preferred), size=size)
    except Exception:
        return ImageFont.load_default()


def fit_font(text: str, max_width: int, start: int, minimum: int, preferred: str = "zh"):
    Image, ImageDraw, _, _, _ = pil_helpers()
    probe = Image.new("RGB", (10, 10))
    draw = ImageDraw.Draw(probe)
    for size in range(start, minimum - 1, -1):
        fnt = load_font(size, preferred)
        box = draw.textbbox((0, 0), text, font=fnt)
        if box[2] - box[0] <= max_width:
            return fnt
    return load_font(minimum, preferred)


def gradient(top: tuple[int, int, int], bottom: tuple[int, int, int]):
    Image, _, _, _, np = pil_helpers()
    arr = np.zeros((HEIGHT, WIDTH, 3), dtype=np.uint8)
    for y in range(HEIGHT):
        a = y / max(1, HEIGHT - 1)
        arr[y, :, :] = [int(top[i] * (1 - a) + bottom[i] * a) for i in range(3)]
    return Image.fromarray(arr, "RGB")


def fit_image(path: str):
    Image, _, _, _, _ = pil_helpers()
    img = Image.open(path).convert("RGB")
    scale = max(WIDTH / img.width, HEIGHT / img.height)
    size = (int(img.width * scale), int(img.height * scale))
    img = img.resize(size)
    left = (img.width - WIDTH) // 2
    top = (img.height - HEIGHT) // 2
    return img.crop((left, top, left + WIDTH, top + HEIGHT))


def paste_logo(img: Any, logo_path: str, x: int, y: int, w: int) -> None:
    if not logo_path or not Path(logo_path).expanduser().exists():
        return
    Image, _, _, _, _ = pil_helpers()
    logo = Image.open(Path(logo_path).expanduser()).convert("RGBA")
    ratio = w / logo.width
    logo = logo.resize((w, max(1, int(logo.height * ratio))))
    img.alpha_composite(logo, (x, y))


def make_cover(spec: dict[str, Any], profile: dict[str, Any]):
    Image, ImageDraw, ImageFilter, _, _ = pil_helpers()
    cover = spec.get("cover", {})
    bg_path = cover.get("background_image", "")
    if bg_path and Path(bg_path).expanduser().exists():
        bg = fit_image(bg_path)
    else:
        bg = gradient((14, 18, 22), (45, 43, 58))
    img = bg.convert("RGBA")
    overlay = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay, "RGBA")
    draw.rectangle((0, 0, WIDTH, HEIGHT), fill=(0, 0, 0, 92))
    draw.polygon([(925, -60), (1190, -60), (880, HEIGHT + 80), (600, HEIGHT + 80)], fill=(207, 166, 78, 160))
    draw.polygon([(1110, -60), (1155, -60), (845, HEIGHT + 80), (800, HEIGHT + 80)], fill=(84, 230, 225, 205))
    img = Image.alpha_composite(img, overlay)
    draw = ImageDraw.Draw(img, "RGBA")

    paste_logo(img, profile.get("logo_path", ""), WIDTH - 180, 86, 150)
    if profile.get("channel_name") and not profile.get("logo_path"):
        draw.text((WIDTH - 92, 120), profile["channel_name"], font=load_font(26), fill=(235, 231, 218, 220), anchor="ma")

    draw.rounded_rectangle((92, 76, 520, 135), radius=30, fill=(245, 68, 80, 248), outline=(255, 255, 255, 180), width=2)
    draw.text((126, 88), cover.get("tagline", "高净值转向"), font=load_font(35), fill=(255, 255, 255, 255))

    title = cover.get("title", "有钱人")
    emphasis = cover.get("emphasis", "不买面子了？")
    draw.text((92, 230), title, font=fit_font(title, 820, 112, 70), fill=(255, 255, 255, 255), stroke_width=5, stroke_fill=(0, 0, 0, 220))
    draw.text((92, 380), emphasis, font=fit_font(emphasis, 920, 104, 62), fill=(255, 72, 82, 255), stroke_width=5, stroke_fill=(0, 0, 0, 230))

    judgment = cover.get("judgment", "消费降级？还是消费觉醒！")
    draw.rounded_rectangle((94, 552, 970, 628), radius=12, fill=(4, 28, 32, 238), outline=(94, 232, 225, 220), width=2)
    draw.text((126, 570), judgment, font=fit_font(judgment, 810, 44, 30), fill=(101, 236, 229, 255))

    metrics = cover.get("metrics") or []
    for i, metric in enumerate(metrics[:3]):
        x = 96 + i * 306
        y = 676
        draw.rounded_rectangle((x, y, x + 274, y + 122), radius=14, fill=(5, 28, 33, 230), outline=(100, 232, 225, 170), width=2)
        draw.text((x + 24, y + 27), str(metric.get("label", "")), font=fit_font(str(metric.get("label", "")), 220, 34, 24), fill=(231, 183, 83, 255))
        draw.text((x + 24, y + 72), str(metric.get("value", "")), font=fit_font(str(metric.get("value", "")), 220, 27, 20), fill=(246, 250, 247, 245))

    right_metrics = cover.get("right_metrics") or []
    for i, metric in enumerate(right_metrics[:3]):
        y = 552 + i * 118
        draw.rounded_rectangle((1230, y, 1788, y + 84), radius=13, fill=(4, 26, 31, 236), outline=(210, 165, 76, 165), width=2)
        draw.text((1260, y + 25), str(metric.get("label", "")), font=load_font(35), fill=(255, 255, 255, 255))
        draw.text((1744, y + 22), str(metric.get("value", "")), font=fit_font(str(metric.get("value", "")), 210, 44, 28), fill=(218, 174, 80, 255), anchor="ra")
    return img.convert("RGB")


def make_outro(spec: dict[str, Any], profile: dict[str, Any]):
    Image, ImageDraw, ImageFilter, _, _ = pil_helpers()
    outro = spec.get("outro", {})
    bg_path = outro.get("background_image", "")
    if bg_path and Path(bg_path).expanduser().exists():
        bg = fit_image(bg_path).convert("RGBA")
    else:
        bg = gradient((8, 15, 18), (22, 35, 37)).convert("RGBA")
    draw = ImageDraw.Draw(bg, "RGBA")
    for x in range(0, WIDTH, 96):
        draw.line([(x, 0), (x - 280, HEIGHT)], fill=(255, 255, 255, 24), width=1)
    for y in range(130, HEIGHT, 140):
        draw.line([(0, y), (WIDTH, y)], fill=(97, 225, 219, 20), width=1)

    glow = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow, "RGBA")
    gd.ellipse((1220, 120, 2030, 930), fill=(197, 159, 75, 42))
    gd.ellipse((-120, 500, 720, 1330), fill=(64, 215, 211, 25))
    bg = Image.alpha_composite(bg, glow.filter(ImageFilter.GaussianBlur(70)))
    draw = ImageDraw.Draw(bg, "RGBA")

    paste_logo(bg, profile.get("logo_path", ""), 146, 210, 285)
    channel_name = profile.get("channel_name", "Your Finance Channel")
    draw.text((150, 560), channel_name, font=fit_font(channel_name, 360, 56, 34), fill=(240, 238, 228, 255))
    draw.text((150, 630), "财经频道", font=load_font(34), fill=(203, 166, 83, 255))

    headline = outro.get("headline", "结论不是消费降级")
    main = outro.get("main", "而是消费觉醒")
    support = outro.get("support", "高净值消费正在从标签溢价，回到真实价值、确定性和长期体验")
    draw.text((560, 205), headline, font=fit_font(headline, 960, 64, 44), fill=(231, 242, 240, 255))
    draw.text((560, 296), main, font=fit_font(main, 920, 86, 56), fill=(255, 255, 250, 255))
    draw.line((562, 395, 1056, 395), fill=(96, 229, 222, 250), width=7)
    draw.text((565, 446), support, font=fit_font(support, 1180, 36, 27), fill=(188, 218, 220, 245))

    cards = outro.get("cards") or []
    for i, card in enumerate(cards[:3]):
        y0 = 556 + i * 128
        draw.rounded_rectangle((565, y0, 1618, y0 + 92), radius=24, fill=(12, 27, 32, 246), outline=(86, 218, 212, 135), width=2)
        draw.ellipse((602, y0 + 30, 634, y0 + 62), fill=(205, 161, 72, 255))
        draw.text((664, y0 + 22), str(card.get("title", "")), font=fit_font(str(card.get("title", "")), 240, 35, 26), fill=(248, 250, 247, 255))
        draw.text((946, y0 + 27), str(card.get("subtitle", "")), font=fit_font(str(card.get("subtitle", "")), 620, 29, 22), fill=(187, 205, 205, 245))

    cta = outro.get("cta", "认同这个判断，欢迎关注")
    footer = outro.get("footer", "看懂消费与产业趋势")
    draw.rounded_rectangle((565, 952, 1128, 1018), radius=33, fill=(205, 161, 72, 255))
    draw.text((846, 986), cta, font=fit_font(cta, 500, 31, 23), fill=(11, 16, 18, 255), anchor="mm")
    draw.text((1386, 986), footer, font=fit_font(footer, 520, 31, 23), fill=(211, 222, 219, 235), anchor="mm")
    return bg.convert("RGB")


def make_nav(spec: dict[str, Any], t: float, total_duration: float):
    Image, ImageDraw, _, _, np = pil_helpers()
    nav_h = 74
    img = Image.new("RGB", (WIDTH, nav_h), (8, 8, 12))
    draw = ImageDraw.Draw(img, "RGBA")
    chapters = spec.get("chapters") or [{"title": "前言", "start": 0, "end": total_duration}]
    normalized = []
    for idx, item in enumerate(chapters):
        start = float(item.get("start") or 0)
        end = item.get("end")
        if end is None:
            end = total_duration
        normalized.append((str(item.get("title", f"Chapter {idx + 1}")), start, float(end)))
    segment_w = WIDTH / len(normalized)
    active_idx = len(normalized) - 1
    for idx, (_, start, end) in enumerate(normalized):
        if start <= t < end:
            active_idx = idx
            break
    for idx, (label, start, end) in enumerate(normalized):
        x0 = int(round(idx * segment_w))
        x1 = int(round((idx + 1) * segment_w))
        active = idx == active_idx
        draw.rectangle((x0, 0, x1, nav_h), fill=(156, 156, 158, 218) if active else (10, 10, 16, 245))
        if idx > 0:
            draw.line((x0, 19, x0, 55), fill=(245, 245, 246, 215), width=5)
        draw.text(((x0 + x1) // 2, 36), label, font=fit_font(label, int(segment_w) - 40, 32, 24), fill=(255, 255, 255, 255), anchor="mm")
        if active:
            pct = min(1.0, max(0.0, (t - start) / max(0.1, end - start)))
            draw.rectangle((x0, nav_h - 6, x0 + int((x1 - x0) * pct), nav_h), fill=(96, 229, 222, 255))
            draw.rectangle((x0, nav_h - 2, x0 + int((x1 - x0) * pct), nav_h), fill=(217, 174, 80, 255))
    return np.asarray(img)


def subtitle_image(zh: str, en: str):
    Image, ImageDraw, _, _, _ = pil_helpers()
    img = Image.new("RGBA", (WIDTH, 190), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img, "RGBA")
    zh_font = fit_font(zh, 1560, 54, 40)
    en_font = fit_font(en, 1560, 31, 23, "en")
    draw.text((WIDTH // 2, 64), zh, font=zh_font, fill=(255, 255, 255, 255), anchor="mm", stroke_width=5, stroke_fill=(0, 0, 0, 210))
    draw.text((WIDTH // 2, 124), en, font=en_font, fill=(255, 255, 255, 246), anchor="mm", stroke_width=3, stroke_fill=(0, 0, 0, 205))
    return img


def make_value_panel(override: dict[str, Any], t: float, duration: float):
    Image, ImageDraw, ImageFilter, _, np = pil_helpers()
    img = gradient((6, 17, 24), (17, 35, 37)).convert("RGBA")
    draw = ImageDraw.Draw(img, "RGBA")
    for x in range(-200, WIDTH + 200, 110):
        draw.line((x, 0, x - 340, HEIGHT), fill=(88, 221, 215, 16), width=1)
    for y in range(120, 840, 98):
        draw.line((100, y, WIDTH - 120, y), fill=(255, 255, 255, 14), width=1)
    glow = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow, "RGBA")
    gd.ellipse((1030, 170, 1880, 900), fill=(98, 224, 217, 46))
    gd.ellipse((90, 210, 720, 960), fill=(205, 161, 72, 32))
    img = Image.alpha_composite(img, glow.filter(ImageFilter.GaussianBlur(76)))
    draw = ImageDraw.Draw(img, "RGBA")

    title = str(override.get("title", "价值迁移"))
    subtitle = str(override.get("subtitle", "从标签溢价转向真实体验与确定性"))
    draw.text((126, 126), title, font=fit_font(title, 880, 62, 42), fill=(255, 255, 250, 255))
    draw.text((128, 202), subtitle, font=fit_font(subtitle, 1080, 35, 26), fill=(204, 223, 224, 245))

    car_y = 600
    draw.rounded_rectangle((270, car_y - 120, 1225, car_y + 74), radius=70, fill=(26, 42, 48, 255))
    draw.polygon([(390, car_y - 120), (615, car_y - 250), (940, car_y - 232), (1132, car_y - 120)], fill=(35, 55, 63, 255))
    draw.line((346, car_y - 52, 1165, car_y - 52), fill=(95, 231, 224, 230), width=7)
    draw.line((426, car_y - 154, 1010, car_y - 145), fill=(218, 178, 88, 210), width=5)
    for cx in (450, 1038):
        draw.ellipse((cx - 86, car_y + 4, cx + 86, car_y + 176), fill=(7, 12, 15, 255))
        draw.ellipse((cx - 45, car_y + 45, cx + 45, car_y + 135), fill=(65, 84, 88, 255))
        draw.ellipse((cx - 20, car_y + 70, cx + 20, car_y + 110), fill=(156, 196, 194, 255))

    station_x = 1330
    label = str(override.get("primary_label", "确定性"))
    draw.rounded_rectangle((station_x, 340, station_x + 190, 770), radius=28, fill=(239, 246, 239, 235))
    draw.rounded_rectangle((station_x + 34, 390, station_x + 156, 496), radius=16, fill=(21, 43, 49, 255))
    draw.rectangle((station_x + 74, 548, station_x + 116, 720), fill=(27, 60, 64, 255))
    draw.line((station_x + 190, 450, 1672, 562), fill=(92, 231, 223, 235), width=8)
    draw.ellipse((1660, 550, 1695, 585), fill=(92, 231, 223, 255))
    draw.text((station_x + 95, 444), label, font=fit_font(label, 120, 32, 22), fill=(231, 246, 241, 255), anchor="mm")

    panel_x = 1188
    draw.rounded_rectangle((panel_x, 128, 1642, 288), radius=28, fill=(12, 30, 36, 245), outline=(92, 231, 223, 130), width=2)
    draw.text((panel_x + 34, 166), str(override.get("panel_title", "价值锚点")), font=fit_font(str(override.get("panel_title", "价值锚点")), 380, 42, 30), fill=(255, 255, 250, 255))
    draw.text((panel_x + 34, 226), str(override.get("panel_subtitle", "")), font=fit_font(str(override.get("panel_subtitle", "")), 390, 30, 22), fill=(191, 217, 219, 245))

    metrics = override.get("metrics") or []
    for i, metric in enumerate(metrics[:3]):
        x = 1210 + i * 196
        y = 822
        draw.rounded_rectangle((x, y, x + 170, y + 92), radius=21, fill=(12, 30, 36, 244), outline=(97, 225, 219, 170), width=2)
        draw.text((x + 85, y + 32), str(metric.get("label", "")), font=fit_font(str(metric.get("label", "")), 146, 26, 20), fill=(95, 231, 224, 255), anchor="mm")
        draw.text((x + 85, y + 67), str(metric.get("value", "")), font=fit_font(str(metric.get("value", "")), 146, 23, 17), fill=(246, 248, 246, 255), anchor="mm")

    pct = min(1.0, max(0.0, t / max(0.1, duration)))
    draw.rounded_rectangle((126, 318, 1045, 334), radius=8, fill=(255, 255, 255, 34))
    draw.rounded_rectangle((126, 318, 126 + int(919 * pct), 334), radius=8, fill=(95, 231, 224, 245))
    return np.asarray(img.convert("RGB"))


def make_caption_clips(spec: dict[str, Any], total_duration: float):
    libs = import_video_libs()
    ImageClip = libs["ImageClip"]
    np = libs["np"]
    clips = []
    for item in spec.get("captions", []):
        start = float(item.get("start", 0))
        end = float(item.get("end", start + 1.5))
        img = subtitle_image(str(item.get("zh", "")), str(item.get("en", "")))
        clip = ImageClip(np.asarray(img)).with_start(start).with_duration(max(0.05, end - start)).with_position(("center", HEIGHT - 205))
        clips.append(clip)
    return clips


def cmd_postprocess(args: argparse.Namespace) -> None:
    libs = import_video_libs()
    CompositeVideoClip = libs["CompositeVideoClip"]
    ImageClip = libs["ImageClip"]
    VideoClip = libs["VideoClip"]
    VideoFileClip = libs["VideoFileClip"]
    concatenate_videoclips = libs["concatenate_videoclips"]
    np = libs["np"]

    spec = load_json(Path(args.spec))
    profile = load_profile(args.profile)
    mpt_dir = Path(args.mpt_dir or profile.get("mpt_dir", ".")).expanduser()
    project_dir = Path(args.project_dir or Path(args.output).expanduser().parent).expanduser()
    input_video = resolve_input_video(args.input, mpt_dir, project_dir / "downloads")
    output = Path(args.output).expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)

    base = VideoFileClip(str(input_video))
    base_duration = float(base.duration)
    total_duration = base_duration
    layers: list[Any] = [base.without_audio()]

    cover_duration = float(spec.get("cover", {}).get("duration", 5.0))
    if cover_duration > 0:
        cover_img = make_cover(spec, profile)
        cover_path = output.parent / "cover-rendered.png"
        cover_img.save(cover_path, quality=95)
        layers.append(ImageClip(np.asarray(cover_img)).with_start(0).with_duration(min(cover_duration, base_duration)))

    outro = spec.get("outro", {})
    outro_duration = float(outro.get("duration", 9.0))
    outro_img = make_outro(spec, profile)
    outro_path = output.parent / "outro-rendered.png"
    outro_img.save(outro_path, quality=95)
    if outro.get("mode", "overlay_tail") == "overlay_tail":
        layers.append(ImageClip(np.asarray(outro_img)).with_start(max(0, base_duration - outro_duration)).with_duration(min(outro_duration, base_duration)))

    for override in spec.get("visual_overrides", []):
        kind = override.get("kind")
        start = float(override.get("start", 0))
        duration = float(override.get("duration", 5))
        if kind == "value_panel":
            layers.append(VideoClip(lambda t, o=override, d=duration: make_value_panel(o, t, d), duration=duration).with_fps(FPS).with_start(start))
        elif kind == "image":
            path = Path(str(override.get("path", ""))).expanduser()
            if path.exists():
                layers.append(ImageClip(str(path)).resized((WIDTH, HEIGHT)).with_start(start).with_duration(duration))
        elif kind == "video":
            path = Path(str(override.get("path", ""))).expanduser()
            if path.exists():
                source = VideoFileClip(str(path)).without_audio()
                scale = max(WIDTH / source.w, HEIGHT / source.h)
                fitted = source.resized(scale).cropped(x_center=source.w * scale / 2, y_center=source.h * scale / 2, width=WIDTH, height=HEIGHT)
                layers.append(fitted.subclipped(0, min(duration, fitted.duration)).with_duration(duration).with_start(start))

    nav = VideoClip(lambda t: make_nav(spec, t, total_duration), duration=total_duration).with_fps(FPS).with_position((0, 0))
    layers.append(nav)
    logo_path = profile.get("logo_path", "")
    if logo_path and Path(logo_path).expanduser().exists():
        layers.append(ImageClip(str(Path(logo_path).expanduser())).resized(width=150).with_duration(total_duration).with_position((WIDTH - 180, 86)).with_opacity(0.88))
    layers.extend(make_caption_clips(spec, total_duration))

    main = CompositeVideoClip(layers, size=(WIDTH, HEIGHT)).with_duration(total_duration).with_audio(base.audio)
    final = main
    if outro.get("mode") == "append":
        outro_clip = ImageClip(np.asarray(outro_img)).with_duration(outro_duration).with_fps(FPS)
        final = concatenate_videoclips([main, outro_clip], method="compose")
        bgm = profile.get("bgm_path", "")
        if bgm and Path(bgm).expanduser().exists():
            # The appended outro gets BGM by re-encoding audio with ffmpeg after the video render.
            pass

    bgm_path = profile.get("bgm_path", "")
    should_mix_bgm = bool(bgm_path and Path(bgm_path).expanduser().exists() and not args.no_bgm)
    render_target = output.with_name(output.stem + ".baseaudio" + output.suffix) if should_mix_bgm else output

    final.write_videofile(
        str(render_target),
        fps=FPS,
        codec="libx264",
        audio_codec="aac",
        bitrate=args.bitrate,
        preset=args.preset,
        threads=args.threads,
        temp_audiofile=str(output.parent / "temp-audio.m4a"),
        remove_temp=True,
    )
    if should_mix_bgm:
        duration = float(final.duration)
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(render_target),
                "-stream_loop",
                "-1",
                "-i",
                str(Path(bgm_path).expanduser()),
                "-filter_complex",
                (
                    f"[1:a]volume={args.bgm_volume},atrim=0:{duration:.3f}[bgm];"
                    "[0:a][bgm]amix=inputs=2:duration=first:dropout_transition=0[a]"
                ),
                "-map",
                "0:v:0",
                "-map",
                "[a]",
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-shortest",
                str(output),
            ],
            check=True,
        )
        render_target.unlink(missing_ok=True)
    base.close()
    print(output)


def cmd_render_reference_assets(args: argparse.Namespace) -> None:
    profile = {"channel_name": "频道名", "logo_path": ""}
    spec = default_spec("reference", profile)
    out = Path(args.output).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    make_cover(spec, profile).save(out / "reference-cover-style.png", quality=95)
    make_outro(spec, profile).save(out / "reference-outro-style.png", quality=95)
    print(out)


def cmd_check(args: argparse.Namespace) -> None:
    profile = load_profile(args.profile)
    mpt_value = args.mpt_dir or profile.get("mpt_dir", "")
    mpt_dir = Path(mpt_value).expanduser() if mpt_value else None
    print(f"profile: {args.profile.expanduser()} {'OK' if profile else 'missing'}")
    print(f"ffmpeg: {shutil.which('ffmpeg') or 'missing'}")
    print(f"git: {shutil.which('git') or 'missing'}")
    print(f"uv: {shutil.which('uv') or 'missing'}")
    if mpt_dir:
        print(f"mpt_dir: {mpt_dir} {'OK' if mpt_dir.exists() else 'missing'}")
        config_file = mpt_dir / "config.toml"
        print(f"pexels key: {'OK' if config_has_key(config_file, 'pexels_api_keys') else 'missing'}")
        print(f"pixabay key: {'OK' if config_has_key(config_file, 'pixabay_api_keys') else 'missing'}")
    print("imagegen: use Codex image generation tool; no external key is needed")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="MoneyPrinter finance video skill helper")
    parser.add_argument("--profile", type=Path, default=PROFILE_PATH)
    sub = parser.add_subparsers(dest="command", required=True)

    init = sub.add_parser("init-profile")
    init.add_argument("--channel-name")
    init.add_argument("--language", default="zh-CN")
    init.add_argument("--logo")
    init.add_argument("--bgm")
    init.add_argument("--voice-name", default="zh-CN-XiaoxiaoNeural-Female")
    init.add_argument("--material-source", choices=["pexels", "pixabay", "local"], default="pexels")
    init.add_argument("--mpt-dir")
    init.add_argument("--force", action="store_true")
    init.set_defaults(func=cmd_init_profile)

    show = sub.add_parser("show-profile")
    show.set_defaults(func=cmd_show_profile)

    boot = sub.add_parser("bootstrap")
    boot.add_argument("--workspace", default=str(Path.home() / "MoneyPrinterTurbo"))
    boot.add_argument("--repo", default=REPO_URL)
    boot.add_argument("--endpoint", default="http://127.0.0.1:8080")
    boot.add_argument("--start-api", action="store_true")
    boot.add_argument("--write-profile", action="store_true", default=True)
    boot.set_defaults(func=cmd_bootstrap)

    keys = sub.add_parser("configure-keys")
    keys.add_argument("--mpt-dir")
    keys.add_argument("--pexels-key")
    keys.add_argument("--pixabay-key")
    keys.add_argument("--video-source", choices=["pexels", "pixabay", "local"])
    keys.set_defaults(func=cmd_configure_keys)

    tmpl = sub.add_parser("spec-template")
    tmpl.add_argument("--topic", required=True)
    tmpl.add_argument("--output", required=True)
    tmpl.set_defaults(func=cmd_spec_template)

    submit = sub.add_parser("submit")
    submit.add_argument("--mpt-dir")
    submit.add_argument("--spec", required=True)
    submit.add_argument("--endpoint", default="http://127.0.0.1:8080")
    submit.add_argument("--poll-interval", type=float, default=5)
    submit.add_argument("--allow-missing-keys", action="store_true")
    submit.set_defaults(func=cmd_submit)

    post = sub.add_parser("postprocess")
    post.add_argument("--spec", required=True)
    post.add_argument("--input", required=True)
    post.add_argument("--output", required=True)
    post.add_argument("--mpt-dir")
    post.add_argument("--project-dir")
    post.add_argument("--bitrate", default="5200k")
    post.add_argument("--preset", default="veryfast")
    post.add_argument("--threads", type=int, default=6)
    post.add_argument("--no-bgm", action="store_true")
    post.add_argument("--bgm-volume", default="0.10")
    post.set_defaults(func=cmd_postprocess)

    ref = sub.add_parser("render-reference-assets")
    ref.add_argument("--output", default="assets")
    ref.set_defaults(func=cmd_render_reference_assets)

    check = sub.add_parser("check")
    check.add_argument("--mpt-dir")
    check.set_defaults(func=cmd_check)
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
