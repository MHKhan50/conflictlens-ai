"""Treaty claims in the reports, checked by TreatyVerify (treaty-status-claim-verification, its own program; command
in TREATYVERIFY_CMD). Sentences naming the PTBT, NPT, CTBT or TPNW are sent to `treatyverify check --json`; each
comes back supported, contradicted or insufficient evidence with the record used. Other treaties are listed as not
covered by the records."""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, List, Optional

TREATY = re.compile(r"\b(NPT|CTBT|PTBT|TPNW|Non-Proliferation Treaty|Test-Ban Treaty|Prohibition of Nuclear Weapons|"
                    r"New START|INF Treaty|Ottawa Treaty|Arms Trade Treaty|Chemical Weapons Convention|"
                    r"Biological Weapons Convention|Convention on Cluster Munitions)\b", re.I)


def sentences_with_treaties(reports: List[Dict]) -> List[Dict]:
    out = []
    for r in reports:
        for s in re.split(r"(?<=[.!?])\s+", " ".join(r.get("text", "").split())):
            if TREATY.search(s):
                out.append({"sentence": s, "source": r.get("source", "")})
    return out


def check(rows: List[Dict], cmd: Optional[str] = None, data_dir: str = "", timeout: int = 120) -> Optional[List[Dict]]:
    exe = (cmd or os.environ.get("TREATYVERIFY_CMD", "")).split()
    if not exe or not rows:
        return None
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "claims.txt"
        f.write_text("\n".join(r["sentence"] for r in rows), encoding="utf-8")
        extra = ["--data-dir", data_dir] if data_dir else []
        try:
            r = subprocess.run([*exe, "check", f"@{f}", "--json", *extra], capture_output=True, text=True,
                               timeout=timeout, check=False)
            res = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 and r.stdout.strip() else None
        except (OSError, subprocess.TimeoutExpired, ValueError, IndexError):
            return None
    if res:
        for row, v in zip(rows, res):
            v["source"] = row["source"]
    return res


def markdown(res: List[Dict]) -> str:
    lines = ["# Treaty claims checked by TreatyVerify", "",
             "Records: UNODA Treaties Database via Our World in Data (yearly status; PTBT, NPT, CTBT, TPNW).", ""]
    for r in res:
        lines.append(f"- **{r['label']}** ({r['source']}): {r['claim']}")
        lines.append(f"  - {r['reason']}" + (f"; record {r['doc_id']}" if r.get("doc_id") else ""))
    return "\n".join(lines) + "\n"
