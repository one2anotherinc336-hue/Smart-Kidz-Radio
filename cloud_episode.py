import datetime
import email.utils
import json
import os
import re
import subprocess
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

import soundfile as sf
from kokoro_onnx import Kokoro

from charter_guard import MISSION_RULES, enforce_safe_script

REPO_DIR = Path(".")
FEED_PATH = REPO_DIR / "feed.xml"
HISTORY_PATH = REPO_DIR / "topics_history.json"
USER = "one2anotherinc336-hue"
REPO = "Smart-Kidz-Radio"
PAGES_HOST = USER + "." + "github" + "." + "io"
BASE_URL = f"https://{PAGES_HOST}/{REPO}"
OWNER_EMAIL = "one2anotherinc336@gmail.com"
SHOW_TITLE = "The World of Smart Kidz Radio"
SHOW_DESC = "Curiosity-packed audio episodes for smart kids, built with a consistent radio host voice."
ITUNES_NS = "http://itunes.com"
ET.register_namespace("itunes", ITUNES_NS)


def next_slug() -> str:
    nums = []
    for p in REPO_DIR.glob("smart-kids-ep*.mp3"):
        m = re.search(r"smart-kids-ep(\d+)\.mp3$", p.name)
        if m:
            nums.append(int(m.group(1)))
    return f"smart-kids-ep{(max(nums) + 1) if nums else 3:02d}"


def write_daily_script(api_key: str, past: list[str]) -> str:
    today = datetime.date.today().isoformat()
    api_host = "generativelanguage" + "." + "googleapis" + "." + "com"
    url = f"https://{api_host}/v1beta/models/gemini-3.5-flash-lite:generateContent"
    avoid = "; ".join(past[-25:]) if past else "rainbows; why the sky is blue"
    prompt = (
        f"{MISSION_RULES} "
        f"Search online for one positive, real-life news story happening around {today} "
        f"that fits elementary school listeners. Avoid repeating: {avoid}. "
        f"Write a lively 60-second radio segment explaining what happened and how kids "
        f"can practice curiosity, fairness, safety, or helping others today."
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "tools": [{"googleSearch": {}}],
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
    )
    with urllib.request.urlopen(req, timeout=90) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    parts = data["candidates"][0]["content"]["parts"]
    raw_text = " ".join(p.get("text", "") for p in parts).strip()
    return enforce_safe_script(raw_text)


def render_mp3(text: str, slug: str) -> Path:
    wav_path = REPO_DIR / f"{slug}.wav"
    mp3_path = REPO_DIR / f"{slug}.mp3"
    kokoro = Kokoro("kokoro-v1.0.onnx", "voices-v1.0.bin")
    blend = (
        kokoro.get_voice_style("am_puck") * 0.65
        + kokoro.get_voice_style("bm_fable") * 0.35
    )
    samples, sample_rate = kokoro.create(text, voice=blend, speed=1.0, lang="en-us")
    sf.write(str(wav_path), samples, sample_rate)
    af = "highpass=f=80,acompressor=threshold=-18dB:ratio=3:attack=5:release=50,loudnorm=I=-16:TP=-1.5:LRA=11"
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(wav_path), "-af", af, "-b:a", "128k", "-ar", "44100", str(mp3_path)],
        check=True,
    )
    wav_path.unlink(missing_ok=True)
    return mp3_path


def duration_seconds(mp3_path: Path) -> int:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(mp3_path)],
        text=True,
    ).strip()
    return max(1, round(float(out)))


def rebuild_feed() -> None:
    rss = ET.Element("rss", {"version": "2.0"})
    channel = ET.SubElement(rss, "channel")
    ET.SubElement(channel, "title").text = SHOW_TITLE
    ET.SubElement(channel, "link").text = BASE_URL
    ET.SubElement(channel, "description").text = SHOW_DESC
    ET.SubElement(channel, "language").text = "en-us"
    ET.SubElement(channel, f"{{{ITUNES_NS}}}author").text = SHOW_TITLE
    ET.SubElement(channel, f"{{{ITUNES_NS}}}explicit").text = "false"
    ET.SubElement(channel, f"{{{ITUNES_NS}}}image", {"href": f"{BASE_URL}/cover.jpg"})
    ET.SubElement(channel, f"{{{ITUNES_NS}}}category", {"text": "Kids & Family"})
    owner = ET.SubElement(channel, f"{{{ITUNES_NS}}}owner")
    ET.SubElement(owner, f"{{{ITUNES_NS}}}name").text = SHOW_TITLE
    ET.SubElement(owner, f"{{{ITUNES_NS}}}email").text = OWNER_EMAIL

    mp3s = sorted(REPO_DIR.glob("smart-kids-ep*.mp3"), key=lambda p: p.name, reverse=True)
    for mp3 in mp3s:
        stat = mp3.stat()
        pub_dt = datetime.datetime.fromtimestamp(stat.st_mtime, tz=datetime.timezone.utc)
        title = mp3.stem.replace("-", " ").title()
        item = ET.SubElement(channel, "item")
        ET.SubElement(item, "title").text = title
        ET.SubElement(item, "description").text = f"{title} on {SHOW_TITLE}."
        ET.SubElement(item, "guid", {"isPermaLink": "false"}).text = f"smart-kids-{mp3.stem}"
        ET.SubElement(item, "pubDate").text = email.utils.format_datetime(pub_dt)
        ET.SubElement(item, "enclosure", {"url": f"{BASE_URL}/{mp3.name}", "type": "audio/mpeg", "length": str(stat.st_size)})
        ET.SubElement(item, f"{{{ITUNES_NS}}}duration").text = str(duration_seconds(mp3))

    ET.indent(rss, space="  ")
    FEED_PATH.write_bytes(ET.tostring(rss, encoding="utf-8", xml_declaration=True))


def main() -> None:
    api_key = os.environ["GEMINI_API_KEY"].strip()
    past = json.loads(HISTORY_PATH.read_text(encoding="utf-8")) if HISTORY_PATH.exists() else [
        "how rainbows form",
        "why the sky is blue",
    ]
    slug = next_slug()
    script_text = write_daily_script(api_key, past)
    render_mp3(script_text, slug)
    rebuild_feed()
    past.append(script_text[:90])
    HISTORY_PATH.write_text(json.dumps(past, indent=2), encoding="utf-8")
    print(f"PUBLISHED {slug}")


if __name__ == "__main__":
    main()
