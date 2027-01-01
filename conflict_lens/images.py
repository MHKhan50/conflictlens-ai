"""Pictures in a report folder: when were they taken, and has the same picture appeared before?

For every image (JPG, PNG, WebP, HEIC if Pillow can open it) in the folders given:
- the camera's own date and GPS position from EXIF, when present (often stripped by social media);
- a small perceptual fingerprint (average hash): the same picture re-used by several sources, or re-posted from an
  older folder (`--image-archive`), is grouped, with the earliest file date;
- the steps of a manual reverse image search to find the picture's first appearance (Google Lens, TinEye, Bing,
  Yandex), which this tool does not do itself: no picture is uploaded anywhere.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Dict, List

EXT = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".tif", ".tiff"}
STEPS = ["Search the picture on Google Lens, TinEye, Bing Visual Search and Yandex Images; sort TinEye by oldest.",
         "Compare the earliest copy's date and place with the claim.",
         "Check shadows, weather, signs and language in the picture against the claimed place and date.",
         "Record the first appearance (link and date) on the claim card."]


def ahash(path: Path, size: int = 8) -> str:
    from PIL import Image

    img = Image.open(path).convert("L").resize((size, size))
    px = list(img.getdata())
    avg = sum(px) / len(px)
    return "".join("1" if p > avg else "0" for p in px)


def distance(a: str, b: str) -> int:
    return sum(x != y for x, y in zip(a, b))


def exif_info(path: Path) -> Dict:
    from PIL import Image

    out: Dict = {}
    try:
        data = Image.open(path).getexif()
    except (OSError, ValueError):
        return out
    raw = data.get_ifd(0x8769).get(36867) or data.get(306)
    if raw:
        try:
            out["taken"] = datetime.strptime(str(raw)[:19], "%Y:%m:%d %H:%M:%S").isoformat(timespec="minutes")
        except ValueError:
            pass
    gps = data.get_ifd(0x8825)
    if gps and 2 in gps and 4 in gps:
        try:
            def deg(v, ref):
                d = float(v[0]) + float(v[1]) / 60 + float(v[2]) / 3600
                return -d if ref in ("S", "W") else d
            out["lat"], out["lon"] = round(deg(gps[2], gps.get(1, "N")), 5), round(deg(gps[4], gps.get(3, "E")), 5)
        except (TypeError, ValueError, IndexError, ZeroDivisionError):
            pass
    return out


def scan(folders: List[Path], archive: List[Path] = (), max_distance: int = 5) -> Dict:
    items = []
    for kind, fs in (("report", folders), ("archive", archive)):
        for f in fs:
            for p in sorted(Path(f).rglob("*")):
                if p.suffix.lower() in EXT:
                    try:
                        h = ahash(p)
                    except (OSError, ValueError):
                        continue
                    items.append({"file": str(p), "folder": kind, "hash": h, "file_date":
                                  datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec="minutes"),
                                  **exif_info(p)})
    groups, used = [], set()
    for i, a in enumerate(items):
        if i in used:
            continue
        g = [a] + [b for j, b in enumerate(items) if j > i and j not in used and distance(a["hash"], b["hash"]) <= max_distance]
        used |= {items.index(b) for b in g}
        if len(g) > 1:
            groups.append({"files": [x["file"] for x in g], "in_archive": any(x["folder"] == "archive" for x in g),
                           "earliest": min((x.get("taken") or x["file_date"]) for x in g)})
    return {"images": items, "same_picture": groups, "reverse_search_steps": STEPS}


def markdown(res: Dict) -> str:
    lines = ["# Pictures", "", f"{len(res['images'])} pictures read on this computer; none uploaded.", "",
             "## The same picture in more than one place", ""]
    for g in res["same_picture"]:
        flag = " **also in the archive: possibly an old picture re-used**" if g["in_archive"] else ""
        lines.append(f"- earliest {g['earliest']}: {', '.join(Path(f).name for f in g['files'])}{flag}")
    if not res["same_picture"]:
        lines.append("- none found")
    lines += ["", "## Camera dates and places", ""]
    for x in res["images"]:
        bits = [f"taken {x['taken']}" if x.get("taken") else "no camera date (often removed by social media)"]
        if "lat" in x:
            bits.append(f"GPS {x['lat']}, {x['lon']}")
        lines.append(f"- {Path(x['file']).name}: {'; '.join(bits)}")
    lines += ["", "## Reverse image search (by hand)", ""] + [f"{i}. {s}" for i, s in enumerate(res["reverse_search_steps"], 1)]
    return "\n".join(lines) + "\n"
