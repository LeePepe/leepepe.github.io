#!/usr/bin/env python3
"""Portable multimodal importer for the blog asset vault."""
from __future__ import annotations
import argparse, hashlib, html, json, os, re, shutil, subprocess, sys
from urllib.parse import urlsplit
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
try:
    from PIL import Image
except ImportError:
    Image = None

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "vault" / "manifest.json"
SHOTS = ROOT / "assets" / "vault" / "shots"
COLLECTED = Path(os.environ.get("COLLECTED_TOOLS_DIR", str(Path.home() / "Development/Personal/collected-tools")))


def _resolve_existing_path(env_key: str, candidates: list[Path]) -> Path:
    override = os.environ.get(env_key)
    if override:
        return Path(override).expanduser()
    for candidate in candidates:
        expanded = candidate.expanduser()
        if expanded.exists():
            return expanded
    return candidates[0].expanduser()


def _tilde_path(path: Path | str) -> str:
    text = str(path)
    home = str(Path.home())
    if text == home:
        return "~"
    if text.startswith(home + "/"):
        return "~" + text[len(home):]
    return text


DESIGN_CATALOG = _resolve_existing_path(
    "DESIGN_CATALOG",
    [
        Path.home() / ".agents/skills/design-studio/scripts/design_catalog.py",
        Path.home() / "Development/user-skills/skills/design-studio/scripts/design_catalog.py",
        Path.home() / ".copilot/skills/design-studio/scripts/design_catalog.py",
    ],
)
DESIGN_VAULT_DIR = os.environ.get("DESIGN_STUDIO_VAULT_DIR") or str(
    _resolve_existing_path(
        "DESIGN_STUDIO_VAULT_DIR",
        [
            Path.home() / "Development/user-skills/skills/design-studio/scripts/data/vault",
            Path.home() / ".agents/skills/design-studio/scripts/data/vault",
            Path.home() / ".copilot/skills/design-studio/references/vault",
        ],
    )
)
DESIGN_CATALOG_PATH = str(
    _resolve_existing_path(
        "DESIGN_CATALOG_PATH",
        [
            Path.home() / "Development/user-skills/skills/design-studio/scripts/data/catalog.json",
            Path.home() / ".agents/skills/design-studio/scripts/data/catalog.json",
            Path.home() / ".copilot/skills/design-studio/references/catalog.json",
        ],
    )
)
BAMA_MEASURE = _resolve_existing_path(
    "BAMA_MEASURE",
    [
        Path.home() / "Development/vendor-cache/collected-tools-repos/bama/skills/design/design-from-app/scripts/measure.swift",
        Path.home() / "Development/Personal/collected-tools/repos/bama/skills/design/design-from-app/scripts/measure.swift",
    ],
)

def slugify(value: str) -> str:
    value = re.sub(r"[^\w\-]+", "-", value.lower(), flags=re.UNICODE).strip("-")
    return value or "asset"

def palette(path: Path):
    if sys.platform == "darwin" and BAMA_MEASURE.is_file():
        try:
            result = subprocess.run(["swift", str(BAMA_MEASURE), "palette", str(path)], capture_output=True, text=True, timeout=30, check=True)
            measured=[]
            for line in result.stdout.splitlines():
                match=re.match(r"(#[0-9A-Fa-f]{6})\s+([0-9.]+)%", line.strip())
                if match: measured.append({"hex":match.group(1).upper(),"pct":float(match.group(2))})
            if measured: return measured[:6]
        except (OSError, subprocess.SubprocessError):
            pass
    if Image is None: raise SystemExit("Pillow is required for validated RGB/RGBA PNG/JPEG palette fallback")
    try:
        with Image.open(path) as source:
            if source.format not in {"PNG", "JPEG"}: raise SystemExit("palette supports PNG and JPEG images only")
            image = source.convert("RGB"); image.thumbnail((300, 300))
            quantized = image.quantize(colors=6, method=Image.Quantize.MEDIANCUT)
            colors = quantized.getcolors(image.width * image.height) or []
            raw = quantized.getpalette(); total = sum(n for n, _ in colors) or 1
            return [{"hex": "#%02X%02X%02X" % tuple(raw[i * 3:i * 3 + 3]), "pct": round(n / total * 100, 1)} for n, i in sorted(colors, reverse=True)[:6]]
    except (OSError, ValueError) as exc:
        raise SystemExit(f"palette measurement failed for {path}: {exc}") from exc

def ocr_result(path: Path) -> dict[str, str]:
    """Return recognized, empty, or unavailable; runtime failures are surfaced."""
    if sys.platform != "darwin": return {"text":"", "status":"unavailable", "error":"Vision requires macOS"}
    swift = '''import Vision
import AppKit
let u = URL(fileURLWithPath: CommandLine.arguments[1])
guard let image = NSImage(contentsOf: u) else { fputs("cannot read image\\n", stderr); exit(2) }
var r = CGRect.zero
guard let rep = image.representations.first, let c = rep.cgImage(forProposedRect: &r, context: nil, hints: nil) else { fputs("cannot create CGImage\\n", stderr); exit(2) }
let req = VNRecognizeTextRequest { request, _ in
    print((request.results as? [VNRecognizedTextObservation] ?? []).compactMap { $0.topCandidates(1).first?.string }.joined(separator: " "))
}
req.recognitionLevel = .fast
do { try VNImageRequestHandler(cgImage: c, options: [:]).perform([req]) } catch { fputs("\\(error.localizedDescription)\\n", stderr); exit(3) }'''
    try:
        result = subprocess.run(["swift", "-e", swift, str(path)], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise SystemExit(f"Vision OCR failed for {path}: {exc}") from exc
    if result.returncode != 0:
        raise SystemExit(f"Vision OCR failed for {path}: {result.stderr.strip() or 'swift exited non-zero'}")
    text=result.stdout.strip()
    return {"text":text, "status":"recognized_text" if text else "empty_text", "error":""}

def ocr(path: Path) -> str:
    return ocr_result(path)["text"]

def load():
    return json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {"schema_version":1,"screenshots":[],"cards":[],"patterns":[],"tools":[],"toolchains":[]}

def save(data):
    MANIFEST.parent.mkdir(parents=True, exist_ok=True); MANIFEST.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

def _is_valid_duplicate_payload(stdout: str | None) -> bool:
    if not stdout:
        return False
    try:
        payload = json.loads(stdout)
    except json.JSONDecodeError:
        return False
    if not isinstance(payload, dict):
        return False
    if payload.get("created") is False and (
        isinstance(payload.get("pattern"), dict)
        or isinstance(payload.get("created_items"), list)
        or isinstance(payload.get("created_cards"), list)
        or isinstance(payload.get("duplicate_items"), list)
    ):
        return True
    if isinstance(payload.get("duplicate_items"), list) and payload["duplicate_items"]:
        return True
    return False


def sync_design_catalog(args, *, image=None, text=None):
    if getattr(args, "no_vault_write", False):
        return None
    if not DESIGN_CATALOG.is_file():
        raise SystemExit(f"design catalog not found: {DESIGN_CATALOG}; use --no-vault-write to opt out")
    is_pattern = getattr(args, "kind", None) == "pattern" and not image
    command = [sys.executable, str(DESIGN_CATALOG), "ingest" if is_pattern else "vault-ingest", "--no-jev"]
    if DESIGN_VAULT_DIR and not is_pattern:
        command += ["--vault-dir", str(DESIGN_VAULT_DIR)]
    if is_pattern:
        command += ["--catalog", str(DESIGN_CATALOG_PATH)]
    if image:
        command += ["--image", str(image), "--measure-palette"]
        if getattr(args, "archetype_ref", None): command += ["--archetype-ref", args.archetype_ref]
        extra_text = text if text is not None else getattr(args, "text", None)
        if extra_text:
            command += ["--text", str(extra_text)]
    else:
        command += ["--text", text or ""]
    if not is_pattern:
        source_url = getattr(args, "source_url", None) or getattr(args, "url", None)
        if source_url:
            if isinstance(source_url, (list, tuple)):
                for u in source_url:
                    if u:
                        command += ["--source-url", str(u)]
            else:
                command += ["--source-url", str(source_url)]
        ref_role = getattr(args, "ref_role", None)
        if ref_role:
            command += ["--ref-role", str(ref_role)]
    result = subprocess.run(command, cwd=ROOT, check=False, capture_output=True, text=True, timeout=30)
    returncode = getattr(result, "returncode", 0)
    if returncode not in (None, 0):
        if returncode == 2 and _is_valid_duplicate_payload(getattr(result, "stdout", None)):
            return result
        raise subprocess.CalledProcessError(
            returncode,
            command,
            output=getattr(result, "stdout", None),
            stderr=getattr(result, "stderr", None),
        )
    return result

def maybe_build(args):
    if not args.no_build:
        subprocess.run([sys.executable, str(ROOT / "build_site.py")], cwd=ROOT, check=True, timeout=30)

def publishing_branch():
    branch=subprocess.check_output(["git","branch","--show-current"], cwd=ROOT, text=True).strip()
    if branch != "master": raise SystemExit("refusing --push: only the publishing master branch is allowed")
    return branch

def image_import(args, data):
    source = Path(args.image).expanduser().resolve()
    if not source.is_file(): raise SystemExit(f"image not found: {source}")
    if Image is None: raise SystemExit("Pillow is required for image import")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    stem = f"{stamp}-{slugify(args.title or source.stem)}"; ext = source.suffix.lower() if source.suffix.lower() in {".png", ".jpg", ".jpeg"} else ".png"
    SHOTS.mkdir(parents=True, exist_ok=True); dest = SHOTS / (stem + ext); thumb = SHOTS / (stem + "-thumb" + ext)
    try:
        with Image.open(source) as image:
            if image.format not in {"PNG", "JPEG"}: raise SystemExit("image import supports PNG and JPEG files only")
            image.convert("RGBA" if ext == ".png" else "RGB").save(dest)
            small = image.copy(); small.thumbnail((960, 960), Image.Resampling.LANCZOS); small.convert("RGBA" if ext == ".png" else "RGB").save(thumb)
            width, height = image.size
    except (OSError, ValueError) as exc:
        raise SystemExit(f"image import failed for {source}: {exc}") from exc
    sync_design_catalog(args, image=dest)
    ocr_data=ocr_result(dest)
    data["screenshots"].append({"id": stem, "title": args.title or source.stem, "image": f"/assets/vault/shots/{dest.name}", "thumbnail": f"/assets/vault/shots/{thumb.name}", "width": width, "height": height, "measured_palette": palette(dest) if getattr(args, "measure_palette", True) else [], "ocr_text": ocr_data["text"], "ocr_status": ocr_data["status"], "ocr_error": ocr_data["error"], "archetype_ref": args.archetype_ref, "platform": args.platform.split(",") if args.platform else [], "notes": args.text or "Imported by vault_ingest.py."})
    return {"mode":"image", "id":stem}

def update_collected_readme(*, title, canonical, kind, note):
    readme = COLLECTED / "README.md"
    if not readme.exists():
        readme.write_text("# Collected Tools\n\n| file | 种別 | one-line summary |\n|---|---|---|\n", encoding="utf-8")
    text = readme.read_text(encoding="utf-8")
    row = f"| [{note.name}]({note.name}) | {kind} | {canonical} |"
    if canonical not in text:
        readme.write_text(text.rstrip() + "\n" + row + "\n", encoding="utf-8")

def canonical_url(raw: str) -> str:
    match = re.match(r"^https?://([^/]+)(/[^?#]*)?", raw.strip(), re.I)
    if not match: raise SystemExit("--url must be an http(s) URL")
    host=match.group(1).lower(); parts=[p for p in (match.group(2) or '').split('/') if p]
    if host in {'github.com','www.github.com'} and len(parts)>=2:
        return f"https://github.com/{parts[0]}/{parts[1].removesuffix('.git')}"
    if host in {'twitter.com','www.twitter.com','x.com','www.x.com'} and len(parts)>=3 and parts[1].lower()=='status':
        return f"https://x.com/{parts[0]}/status/{parts[2]}"
    path='/' + '/'.join(parts) if parts else ''
    return f"https://{host}{path}"

def url_import(args, data):
    canonical = canonical_url(args.url)
    parsed = urlsplit(canonical)
    label = args.title or parsed.netloc + parsed.path
    source_id = slugify(label)
    existing = next((x for x in data.get("sources", []) if x.get("source_uri") == canonical or x.get("canonical_url") == canonical), None)
    if not args.no_vault_write:
        COLLECTED.mkdir(parents=True, exist_ok=True); note = COLLECTED / f"{source_id}.md"
        body = f"# {label}\n\n{args.text or 'Saved source for the asset vault.'}\n\n- link: {canonical}\n- 形態: {args.kind}\n\n## 实际に使ったメモ\n_待使用。_\n"
        if note.exists():
            previous = note.read_text(encoding="utf-8")
            if canonical not in previous:
                note.write_text(previous.rstrip() + f"\n\n## Additional source\n- link: {canonical}\n- 形態: {args.kind}\n", encoding="utf-8")
        else:
            note.write_text(body, encoding="utf-8")
        update_collected_readme(title=label, canonical=canonical, kind=args.kind, note=note)
    if not existing: data.setdefault("sources", []).append({"source_id": source_id, "name": label, "source_uri": canonical, "canonical_url": canonical, "form": "url", "kind": args.kind, "design_integration": "pending catalog sync" if args.text else "not requested", "learning_state": "not_recorded", "core_usage": args.text or "Saved via vault_ingest.py", "reference_links": [canonical]})
    if args.text:
        sync_design_catalog(args, text=args.text)
    return {"mode":"url", "url":canonical, "deduped": bool(existing)}

def text_import(args, data):
    result = sync_design_catalog(args, text=args.text)
    payload = {}
    if result and result.stdout:
        try:
            payload = json.loads(result.stdout)
        except json.JSONDecodeError as exc:
            raise SystemExit(f"design catalog returned invalid JSON: {exc}") from exc
    created = []
    if isinstance(payload, dict):
        for key in ("created_cards", "created_items"):
            items = payload.get(key)
            if isinstance(items, list) and items:
                created.extend(item for item in items if isinstance(item, dict))
                break
        if not created and isinstance(payload.get("pattern"), dict):
            created.append(payload["pattern"])
        if not created and isinstance(payload.get("duplicate_items"), list):
            created.extend(item for item in payload["duplicate_items"] if isinstance(item, dict) and item.get("id"))
    if not created:
        raise SystemExit("design catalog returned no structured card; refusing TEXT stub")
    target = "patterns" if getattr(args, "kind", None) == "pattern" else "cards"
    bucket = data.setdefault(target, [])
    deduped = False
    now_iso = datetime.now(timezone.utc).isoformat()
    for entry in created:
        entry = dict(entry)
        entry_id = entry.get("id")
        existing_idx = next((idx for idx, existing in enumerate(bucket) if existing.get("id") and existing.get("id") == entry_id), None)
        if existing_idx is not None:
            merged = dict(bucket[existing_idx])
            merged.update(entry)
            merged.setdefault("created_at", now_iso)
            bucket[existing_idx] = merged
            deduped = True
        else:
            entry.setdefault("created_at", now_iso)
            bucket.append(entry)
    return {
        "mode": "text",
        "id": created[0].get("id"),
        "created_count": len(created),
        "deduped": deduped,
        "route_stage": payload.get("route_stage"),
    }


def sync_authoritative_vault(data, vault_dir: Path | None = None, catalog_path: Path | None = None):
    vault_root = Path(vault_dir or DESIGN_VAULT_DIR).expanduser()
    cat_file = Path(catalog_path or DESIGN_CATALOG_PATH).expanduser()
    from vault_components import normalize_title

    platform_files = ("desktop-macos", "mobile-ios", "web")
    union_cards: dict[str, dict] = {}
    existing_cards = {card["id"]: card for card in data.get("cards", []) if isinstance(card, dict) and card.get("id")}

    for plat_name in platform_files:
        vpath = vault_root / f"{plat_name}.json"
        if not vpath.is_file():
            continue
        vdata = json.loads(vpath.read_text(encoding="utf-8"))
        for raw_item in vdata.get("inspirations", []):
            if not isinstance(raw_item, dict) or not raw_item.get("id"):
                continue
            cid = raw_item["id"]
            item = normalize_title(dict(raw_item))
            if cid not in union_cards:
                base = dict(existing_cards.get(cid, {}))
                base.update(item)
                base["source_platforms"] = [plat_name]
                base["platform_variants"] = {plat_name: dict(raw_item)}
                base["standard_variants"] = {}
                union_cards[cid] = base
            else:
                if plat_name not in union_cards[cid]["source_platforms"]:
                    union_cards[cid]["source_platforms"].append(plat_name)
                union_cards[cid]["platform_variants"][plat_name] = dict(raw_item)
            union_cards[cid]["standard_variants"][plat_name] = {
                "desktop_macos_implementation": raw_item.get("desktop_macos_implementation"),
                "mobile_ios_implementation": raw_item.get("mobile_ios_implementation"),
                "web_implementation": raw_item.get("web_implementation"),
                "native_guardrails": raw_item.get("native_guardrails"),
                "token_guardrails": raw_item.get("token_guardrails"),
            }

    for cid, entry in existing_cards.items():
        if cid not in union_cards:
            union_cards[cid] = dict(entry)

    for cid, entry in union_cards.items():
        if "semantic_palette" not in entry:
            text_blob = json.dumps(entry, ensure_ascii=False)
            hexes = list(dict.fromkeys(h.upper() for h in re.findall(r"#[0-9A-Fa-f]{6}", text_blob)))
            entry["semantic_palette"] = [{"hex": h, "role": f"source color {i}"} for i, h in enumerate(hexes, 1)]
        if "apple_native_primitives" not in entry:
            entry["apple_native_primitives"] = list(
                dict.fromkeys(
                    re.findall(
                        r"\b(?:SwiftUI|UIKit|AppKit|GlassEffectContainer|DragGesture|Canvas|CSS|Web)\b",
                        json.dumps(entry, ensure_ascii=False),
                    )
                )
            )

    if union_cards:
        data["cards"] = [union_cards[key] for key in sorted(union_cards)]
        data["card_union_count"] = len(data["cards"])
        data["card_source_files"] = [_tilde_path(vault_root / f"{plat}.json") for plat in platform_files if (vault_root / f"{plat}.json").is_file()]
        if isinstance(data.get("provenance"), dict):
            data["provenance"]["design_catalog"] = _tilde_path(vault_root / "desktop-macos.json")
            data["provenance"]["motion_catalog"] = _tilde_path(cat_file)

    if cat_file.is_file():
        cat = json.loads(cat_file.read_text(encoding="utf-8"))
        existing_patterns = {p["id"]: p for p in data.get("patterns", []) if isinstance(p, dict) and p.get("id")}
        merged_patterns = []
        seen_pids = set()
        for pat in cat.get("patterns", []):
            if not isinstance(pat, dict) or not pat.get("id"):
                continue
            pid = pat["id"]
            seen_pids.add(pid)
            base_pat = dict(existing_patterns.get(pid, {}))
            base_pat.update(pat)
            merged_patterns.append(normalize_title(base_pat))
        for pid, pat in existing_patterns.items():
            if pid not in seen_pids:
                merged_patterns.append(normalize_title(dict(pat)))
        data["patterns"] = merged_patterns

        existing_tools = {t["id"]: t for t in data.get("tools", []) if isinstance(t, dict) and t.get("id")}
        existing_toolchains = {t["id"]: t for t in data.get("toolchains", []) if isinstance(t, dict) and t.get("id")}
        merged_tools = []
        merged_toolchains = []
        seen_tids = set()
        for tool in cat.get("tools", []):
            if not isinstance(tool, dict) or not tool.get("id"):
                continue
            tid = tool["id"]
            seen_tids.add(tid)
            t_entry = dict(existing_tools.get(tid, {}))
            t_entry.update(tool)
            merged_tools.append(t_entry)
            if tid in existing_toolchains:
                tc_entry = dict(existing_toolchains[tid])
            else:
                tc_entry = dict(tool)
            merged_toolchains.append(tc_entry)
        for tid, tc in existing_toolchains.items():
            if tid not in seen_tids:
                merged_toolchains.append(dict(tc))
        data["tools"] = merged_tools
        data["toolchains"] = merged_toolchains

    return {
        "mode": "sync-vault",
        "card_count": len(data.get("cards", [])),
        "pattern_count": len(data.get("patterns", [])),
        "toolchain_count": len(data.get("toolchains", [])),
    }

def source_prose(value: str) -> str:
    value = re.sub(r"<br\s*/?>", "\n", value, flags=re.I)
    value = re.sub(r"!\[[^]]*\]\([^)]*\)", "", value)
    value = re.sub(r"\[([^]]+)\]\([^)]*\)", r"\1", value)
    value = re.sub(r"</?(?:a|div|p|span|img|h[1-6]|strong|em|code|pre|ul|ol|li)\b[^>]*>", "", value, flags=re.I)
    return html.unescape(value.replace("`", "").replace("**", "").replace(r"\|", "|")).strip()


def source_links(text: str) -> list[str]:
    links = []
    text = re.sub(r"!\[[^]]*\]\([^)]*\)", "", text)
    for match in re.findall(r"https?://[^\s<>\"'`]+", html.unescape(text)):
        url = match.rstrip(").,;:!?]}")
        try:
            host = (urlsplit(url).hostname or "").lower()
        except ValueError:
            continue
        if not host or host in {"localhost", "127.0.0.1", "::1", "shields.io"} or host.endswith((".localhost", ".shields.io")):
            continue
        if url not in links:
            links.append(url)
    return links


def source_table_rows(text: str) -> dict[str, dict]:
    """Read only the two authoritative top-level routing/state tables."""
    rows = {}
    headers = []
    state = table = ""
    for number, line in enumerate(text.splitlines(), 1):
        if line.startswith("## "):
            headers = []
            heading = re.search(r"(Table [12]).*learning_state\s*=\s*(learned|queued)", line)
            table, state = heading.groups() if heading else ("", "")
        if not state or not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
        if any("(`source_id`)" in cell for cell in cells):
            headers = [re.search(r"`([^`]+)`", cell).group(1) if "`" in cell else cell for cell in cells]
        elif headers and len(cells) == len(headers) and not re.fullmatch(r"[-: ]+", cells[0]):
            row = dict(zip(headers, cells))
            source_id = source_prose(row["source_id"])
            if source_id in rows:
                raise SystemExit(f"duplicate source table entry: {source_id}")
            rows[source_id] = {**row, "learning_state": state, "table": table, "line": number}
    if not rows:
        raise SystemExit("no collected-tools routing/state table rows found")
    return rows


def refresh_source_snapshot(data, directory: Path):
    names = ("README.md", "hallmark.md", "tenfold-design-skill.md")
    inputs = {name: (directory / name).read_text(encoding="utf-8") for name in names}
    rows = source_table_rows(inputs["README.md"])
    sources = {source["source_id"]: source for source in data.get("sources", [])}
    for source_id, row in rows.items():
        route_key = "design_integration" if row["learning_state"] == "learned" else "design_routing_ref"
        source = {
            "source_id": source_id,
            "source_uri": canonical_url(source_prose(row["source_uri"])),
            "local_path": source_prose(row["local_path"]),
            "form": "repo",
            "design_integration": source_prose(row[route_key]),
            "learning_state": row["learning_state"],
            "learning_evidence": f"README.md:{row['line']} · {row['table']} · learning_state = {row['learning_state']}",
        }
        if row["learning_state"] == "queued":
            question, _, why_now = row["question"].partition("<br>")
            source.update(design_routing_ref=source["design_integration"], topic_key=source_prose(row["topic_key"]),
                          question=re.sub(r"^问题[：:]\s*", "", source_prose(question)),
                          why_now=re.sub(r"^证据[：:]\s*", "", source_prose(why_now)))
            source["core_usage"] = source["question"]
        else:
            source["reconciliation"] = source_prose(row["对账结论"])
            source["core_usage"] = source["reconciliation"]
        source["reference_links"] = [source["source_uri"]]
        sources[source_id] = source

    def note_field(text, label):
        match = re.search(rf"^- {re.escape(label)}[:：]\s*(.+)$", text, re.M)
        return source_prose(match.group(1)) if match else ""

    for source_id, name in (("hallmark", "hallmark.md"), ("tenfold", "tenfold-design-skill.md")):
        text = inputs[name]
        if source_id == "tenfold" and source_id not in rows:
            if name not in inputs["README.md"]:
                raise SystemExit("Tenfold note is not registered in collected-tools/README.md")
            paragraphs = text.split("\n\n")
            summary = next(p for p in paragraphs if p.strip() and not p.startswith("#"))
            repo = canonical_url(note_field(text, "リポジトリ"))
            sources[source_id] = {
                "source_id": source_id, "source_uri": repo,
                "local_path": name + (" + repos/tenfold" if (directory / "repos/tenfold").is_dir() else ""),
                "learning_state": "not_recorded",
                "learning_evidence": "README.md registers the note but neither learning_state table classifies tenfold.",
                "design_integration": note_field(text, "本地适配"),
                "core_usage": source_prose(summary),
                "usage_notes": note_field(text, "外部 workflow"),
            }
        source = sources[source_id]
        source["form"] = note_field(text, "形態")
        source["reference_links"] = source_links(source["source_uri"] + "\n" + text)
        source["note_path"] = name
        if "## 实际に使ったメモ" in text:
            source["usage_state"] = source_prose(text.split("## 实际に使ったメモ", 1)[1]).strip("_").strip()
        if source_id == "hallmark":
            workflow = text.split("## 核心 3 ステップワークフロー", 1)[1].split("\n## ", 1)[0]
            source["usage_notes"] = source_prose(workflow.split("\n", 1)[1])
    data["sources"] = [sources[key] for key in sorted(sources)]
    data["source_inventory_count"] = len(data["sources"])
    data["source_snapshot"] = {"inputs": [{"path": f"Personal/collected-tools/{name}", "sha256": hashlib.sha256(text.encode()).hexdigest()} for name, text in inputs.items()],
                               "boundary": "Top-level tables and Hallmark/Tenfold notes only; no repo README scraping or knowledge-vault reads."}
    return {"mode": "refresh-sources", "source_count": len(data["sources"])}


def commit_changes():
    allowed = {"scripts/vault_ingest.py", "scripts/README.md", "build_site.py", "index.html", "vault/manifest.json", "vault/index.html"}
    allowed.update(str(path.relative_to(ROOT)) for path in SHOTS.glob("*") if path.is_file())
    staged = subprocess.check_output(["git", "diff", "--cached", "--name-only", "-z"], cwd=ROOT, text=True).split("\0")
    if set(filter(None, staged)) - allowed:
        raise SystemExit("refusing --commit: unrelated staged paths exist")
    changed = subprocess.check_output(["git", "diff", "HEAD", "--name-only", "-z"], cwd=ROOT, text=True).split("\0")
    untracked = subprocess.check_output(["git", "ls-files", "--others", "--exclude-standard", "-z"], cwd=ROOT, text=True).split("\0")
    paths = sorted(path for path in allowed & set(changed + untracked) if (ROOT / path).is_file())
    if not paths:
        raise SystemExit("no importer/build changes to commit")
    subprocess.run(["git", "add", "--", *paths], cwd=ROOT, check=True, timeout=30)
    subprocess.run(["git", "commit", "-m", "chore: ingest asset vault item", "-m", "Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>"], cwd=ROOT, check=True, timeout=30)


def main():
    p=argparse.ArgumentParser(); group=p.add_mutually_exclusive_group(); group.add_argument("--image"); group.add_argument("--url"); group.add_argument("--refresh-sources", action="store_true", help="refresh the offline source snapshot from top-level collected-tools tables/notes (read-only)"); group.add_argument("--sync-vault", action="store_true", help="sync authoritative design-studio vault cards, patterns, and toolchains into manifest.json")
    p.add_argument("--title"); p.add_argument("--text", dest="text", default=None); p.add_argument("--kind", choices=["tool","inspiration","vault","pattern"], default="inspiration"); p.add_argument("--archetype-ref"); p.add_argument("--source-url", dest="source_url", default=None); p.add_argument("--ref-role", dest="ref_role", default=None); p.add_argument("--platform", default=""); p.add_argument("--measure-palette", dest="measure_palette", action="store_true", default=True); p.add_argument("--no-measure-palette", dest="measure_palette", action="store_false"); p.add_argument("--no-vault-write", action="store_true"); p.add_argument("--no-build", action="store_true"); p.add_argument("--commit", action="store_true"); p.add_argument("--push", action="store_true")
    args=p.parse_args()
    if not args.image and not args.url and not args.text and not args.refresh_sources and not args.sync_vault: p.error("one of --image, --url, --text, --refresh-sources, or --sync-vault is required")
    if (args.refresh_sources or args.sync_vault) and args.text: p.error("--refresh-sources/--sync-vault cannot be combined with --text")
    data=load()
    result=refresh_source_snapshot(data, COLLECTED) if args.refresh_sources else sync_authoritative_vault(data) if args.sync_vault else image_import(args,data) if args.image else url_import(args,data) if args.url else text_import(args,data)
    if not args.refresh_sources:
        data["updated_at"] = datetime.now(timezone.utc).isoformat()
    save(data); maybe_build(args)
    if args.commit:
        commit_changes()
    if args.push:
        publishing_branch(); subprocess.run(["git","push","origin","master"], cwd=ROOT, check=True, timeout=30)
    print(json.dumps(result, ensure_ascii=False))
if __name__ == "__main__": main()
