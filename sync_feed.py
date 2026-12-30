import os
import subprocess
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path

repo_dir = Path(__file__).resolve().parent
owner = "one2anotherinc336-hue"
repo = "Smart-Kidz-Radio"
base_url = "https://" + owner + "." + "github" + "." + "io/" + repo
feed_url = f"{base_url}/feed.xml"
hub_url = "https://appspot.com"

itunes_ns = "http://www." + "itunes." + "com/dtds/podcast-1.0.dtd"
atom_ns = "http://w3.org"
ET.register_namespace("itunes", itunes_ns)
ET.register_namespace("atom", atom_ns)

email_file = repo_dir / ".owner_email"
owner_email = os.environ.get("PODCAST_OWNER_EMAIL", "").strip()
if not owner_email and email_file.exists():
    owner_email = email_file.read_text(encoding="utf-8").strip()

rss = ET.Element("rss", {"version": "2.0"})
channel = ET.SubElement(rss, "channel")
ET.SubElement(channel, "title").text = "Smart Kidz Radio"
ET.SubElement(channel, "link").text = f"{base_url}/"
ET.SubElement(channel, "description").text = "Bite-sized science adventures for curious kids."
ET.SubElement(channel, "language").text = "en-us"
ET.SubElement(channel, f"{{{atom_ns}}}link", {"href": feed_url, "rel": "self", "type": "application/rss+xml"})
ET.SubElement(channel, f"{{{atom_ns}}}link", {"href": hub_url, "rel": "hub"})
ET.SubElement(channel, f"{{{itunes_ns}}}author").text = "Smart Kidz Radio"
ET.SubElement(channel, f"{{{itunes_ns}}}explicit").text = "false"
ET.SubElement(channel, f"{{{itunes_ns}}}category", {"text": "Kids & Family"})
ET.SubElement(channel, f"{{{itunes_ns}}}image", {"href": f"{base_url}/cover.jpg"})
if owner_email:
    owner_el = ET.SubElement(channel, f"{{{itunes_ns}}}owner")
    ET.SubElement(owner_el, f"{{{itunes_ns}}}name").text = "Smart Kidz Radio"
    ET.SubElement(owner_el, f"{{{itunes_ns}}}email").text = owner_email

mp3s = sorted(repo_dir.glob("smart-kids-ep*.mp3"), key=lambda p: p.name, reverse=True)
for ep in mp3s:
    st = ep.stat()
    if st.st_size == 0:
        continue
    slug = ep.stem
    ep_num = slug.replace("smart-kids-ep", "").lstrip("0") or "1"
    title = slug.replace("-", " ").title()
    desc = f"{title} on Smart Kidz Radio."
    meta = ep.with_suffix(".txt")
    if meta.exists():
        lines = [ln.strip() for ln in meta.read_text(encoding="utf-8").splitlines() if ln.strip()]
        if lines:
            title = lines[0]
        if len(lines) > 1:
            desc = " ".join(lines[1:])
    dur = max(1, round(float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(ep)],
        text=True,
    ).strip())))
    pub_dt = datetime.fromtimestamp(st.st_mtime, tz=timezone.utc)
    item = ET.SubElement(channel, "item")
    ET.SubElement(item, "title").text = title
    ET.SubElement(item, "description").text = desc
    ET.SubElement(item, "guid", {"isPermaLink": "false"}).text = slug
    ET.SubElement(item, "pubDate").text = format_datetime(pub_dt)
    ET.SubElement(item, "enclosure", {"url": f"{base_url}/{ep.name}", "type": "audio/mpeg", "length": str(st.st_size)})
    ET.SubElement(item, f"{{{itunes_ns}}}episode").text = ep_num
    ET.SubElement(item, f"{{{itunes_ns}}}duration").text = str(dur)

ET.indent(rss, space="  ")
out = repo_dir / "feed.xml"
ET.ElementTree(rss).write(out, encoding="utf-8", xml_declaration=True)
print(f"OK: wrote {out.name} ({len(mp3s)} episodes)")
