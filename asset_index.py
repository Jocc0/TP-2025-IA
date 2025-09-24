# asset_index.py
from __future__ import annotations
from pathlib import Path
from typing import Dict, Iterable, Tuple
import re

LANGS = ("en", "es", "fr")
SERIES = ("fw", "gs", "lw")       # ajoute d'autres si besoin
COVER_BASENAMES = ("cover", "front")

def _iter_roots(roots: Iterable[Path]) -> Iterable[Path]:
    for r in roots:
        rp = Path(r)
        if rp.exists():
            yield rp

def _is_image(p: Path) -> bool:
    return p.suffix.lower() in (".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".pdf")

def _code_from_path(p: Path) -> str | None:
    parts = [x.lower() for x in p.parts]
    for i, part in enumerate(parts):
        if part == "skins" and i >= 1:
            return parts[i - 1]
    for part in parts:
        if re.fullmatch(r"[0-9a-z]{2,8}", part):
            return part
    return None

def _lang_from_root_or_path(root: Path, p: Path) -> str | None:
    pos = p.as_posix().lower()
    for L in LANGS:
        if f"/{L}/" in pos or root.as_posix().lower().endswith(f"/{L}"):
            return L
    return None

def _suffixes_for(p: Path, root: Path) -> list[str]:
    """
    Construit plusieurs clés de suffixe pour un lookup rapide par 'queue de chemin'.
    On commence après 'images-<lang>/' ou '<lang>/' si présent, puis on ajoute
    des queues courtes (2..5 segments) + le simple nom de fichier.
    """
    posix = p.as_posix().lower()
    parts = posix.split("/")
    anchor_idx = 0
    for i, seg in enumerate(parts):
        if seg.startswith("images-") and i + 1 < len(parts):
            anchor_idx = i + 1
            break
        if seg in LANGS:
            anchor_idx = i + 1
            break

    media_dirs = {"gif", "png", "jpeg", "jpg", "svg", "pdf", "webp"}
    suffixes: list[str] = []
    tail = "/".join(parts[anchor_idx:])
    if tail:
        suffixes.append(tail)
    if anchor_idx < len(parts) and parts[anchor_idx] in media_dirs:
        after_media = "/".join(parts[anchor_idx + 1 :])
        if after_media:
            suffixes.append(after_media)
    for k in range(2, 6):
        if len(parts) >= k:
            last = "/".join(parts[-k:])
            if last not in suffixes:
                suffixes.append(last)
    fname = parts[-1]
    if fname not in suffixes:
        suffixes.append(fname)

    out, seen = [], set()
    for s in suffixes:
        s2 = re.sub(r"/+", "/", s.strip("/"))
        if s2 and s2 not in seen:
            seen.add(s2)
            out.append(s2)
    return out

def build_asset_index(
    roots: Iterable[Path],
) -> tuple[Dict[tuple[str, str], Path], Dict[str, Path], Dict[str, list[Path]]]:
    """
    Retourne:
      - cover_index: {(lang, code) -> chemin cover}
      - media_index: {nom_de_fichier -> chemin absolu}
      - suffix_index: {queue_de_chemin_normalisée -> [chemins]}
    """
    cover_index: Dict[tuple[str, str], Path] = {}
    media_index: Dict[str, Path] = {}
    suffix_index: Dict[str, list[Path]] = {}

    for root in _iter_roots(roots):
        try:
            for p in root.rglob("*"):
                if not p.is_file() or not _is_image(p):
                    continue

                fname = p.name.lower()
                media_index.setdefault(fname, p)

                for key in _suffixes_for(p, root):
                    suffix_index.setdefault(key, []).append(p)

                low = p.as_posix().lower()
                is_cover_name = any(b in fname for b in COVER_BASENAMES)
                if not is_cover_name and "/skins/ebook/" not in low:
                    continue

                code = _code_from_path(p)
                lang = _lang_from_root_or_path(root, p)
                if not code or not lang:
                    continue

                key = (lang, code)
                old = cover_index.get(key)
                rank = 0
                if "/skins/ebook/" in low and "cover" in fname:
                    rank = 3
                elif "cover" in fname:
                    rank = 2
                elif "front" in fname:
                    rank = 1

                if old is None:
                    cover_index[key] = p
                    setattr(cover_index[key], "rank", rank)
                else:
                    old_rank = getattr(old, "rank", 0)
                    if rank > old_rank:
                        cover_index[key] = p
                        setattr(cover_index[key], "rank", rank)
        except Exception:
            continue

    return cover_index, media_index, suffix_index
