# app_media.py
from __future__ import annotations
from flask import Blueprint, current_app, send_file, abort, request, session as flask_session, jsonify
from pathlib import Path
import mimetypes, re
from datetime import timedelta

media_bp = Blueprint("media", __name__)

# ---------- helpers ----------
def _normcase(s: str) -> str:
    return s.replace("\\", "/")

def _safe_join(root: Path, rel: Path) -> Path:
    p = (root / rel).resolve()
    root_res = root.resolve()
    if root_res in p.parents or p == root_res or str(p).startswith(str(root_res)):
        return p
    raise ValueError("unsafe path")

def _strip_qf(p: str) -> str:
    i = p.find("?")
    j = p.find("#")
    cut = len(p)
    if i != -1: cut = min(cut, i)
    if j != -1: cut = min(cut, j)
    return p[:cut]

def _collapse(path: str) -> str:
    parts = []
    for seg in path.split("/"):
        if seg in ("", "."):
            continue
        if seg == "..":
            if parts: parts.pop()
            continue
        parts.append(seg)
    return "/".join(parts)

SERIES = {"fw", "gs", "lw"}
SUBFOLDERS = {"ill", "ills", "illu", "illustration", "illustrations", "skin", "skins", "ebook"}

def _extract_ctx(rel_path: str):
    path_low = rel_path.lower()
    base = Path(rel_path).name.lower()
    lang = (flask_session.get("lang") or "en").lower()
    code = None
    m = re.search(r"/([0-9a-z]{2,8})(?:/|$)", path_low)
    if m:
        code = m.group(1)
    else:
        ref = (request.referrer or "").lower()
        m2 = re.search(r"/book/([0-9a-z]{2,8})", ref)
        if m2:
            code = m2.group(1)
    serie = None
    for s in SERIES:
        if f"/{s}/" in path_low:
            serie = s
            break
    return lang, code, serie, base

def _contextual_search(roots, lang, code, serie, base):
    patterns = []
    ser = serie or "*"
    if code:
        patterns += [
            f"**/{lang}/jpeg/{ser}/{code}/skins/**/{base}",
            f"**/{lang}/{ser}/{code}/skins/**/{base}",
            f"**/{lang}/{ser}/{code}/skin/**/{base}",
            f"**/{lang}/{ser}/{code}/ill/**/{base}",
            f"**/{lang}/{ser}/{code}/ills/**/{base}",
            f"**/{lang}/{ser}/{code}/illustration/**/{base}",
            f"**/{lang}/{ser}/{code}/illustrations/**/{base}",
            f"**/{lang}/images-{lang}/*/{ser}/{code}/**/{base}",
            f"**/{lang}/{ser}/{code}/**/{base}",
        ]
    patterns += [f"**/{lang}/**/{base}", f"**/**/{base}"]
    for root in roots:
        for pat in patterns:
            for p in root.glob(pat):
                if p.is_file():
                    return p
    return None

def _rank_candidate(p: Path, lang: str, code: str | None, serie: str | None) -> int:
    low = p.as_posix().lower()
    r = 0
    if f"/{lang}/" in low or f"images-{lang}/" in low: r += 4
    if code and f"/{code}/" in low: r += 3
    if serie and f"/{serie}/" in low: r += 2
    if "/skins/" in low or "/ill/" in low or "/ills/" in low or "/illustration" in low: r += 1
    return r

# ---------- resolver ----------
def _find_media_on_disk(rel_path: str) -> Path | None:
    roots = [Path(p) for p in current_app.config.get("AON_IMAGE_DIRS", [])]

    raw = rel_path.replace("\\", "/").lstrip("/")
    raw = _strip_qf(raw).removeprefix("file:").removeprefix("./")
    raw = _collapse(raw)

    lang = (flask_session.get("lang") or "en").lower()
    base = Path(raw).name.lower()
    ext = Path(raw).suffix.lower()
    MEDIA_DIRS_BY_EXT = {
        ".jpg": ["jpeg", "jpg"],
        ".jpeg": ["jpeg", "jpg"],
        ".png": ["png"],
        ".gif": ["gif"],
        ".svg": ["svg"],
        ".pdf": ["pdf"],
        ".webp": ["webp"],
    }
    types = MEDIA_DIRS_BY_EXT.get(ext, [])

    # 1) essais directs & variantes
    variants = [raw]
    if not raw.startswith((f"{lang}/", f"images-{lang}/")):
        variants += [f"{lang}/{raw}", f"images-{lang}/{raw}"]
    if raw.startswith("images/"):
        variants.append(raw[len("images/") :])

    first = (raw.split("/", 1) + [""])[0].lower()
    has_media_dir = first in {"gif", "png", "jpeg", "jpg", "svg", "pdf", "webp"}
    if not has_media_dir and types:
        for t in types:
            variants += [f"{t}/{raw}", f"{lang}/{t}/{raw}", f"images-{lang}/{t}/{raw}"]

    seen, cand_variants = set(), []
    for v in variants:
        v2 = _collapse(v.strip("/"))
        if v2 and v2 not in seen:
            seen.add(v2)
            cand_variants.append(v2)

    for relv in cand_variants:
        rel = Path(_normcase(relv))
        for root in roots:
            try:
                cand = _safe_join(root, rel)
                if cand.exists() and cand.is_file():
                    return cand
            except Exception:
                pass

    # 2) index par nom
    idx = current_app.config.get("MEDIA_INDEX", {})
    hit = idx.get(base)
    if hit:
        ph = Path(hit)
        if ph.exists():
            return ph

    # 2b) index par suffixe
    suff = current_app.config.get("MEDIA_SUFFIX_INDEX", {})
    tails = [relv, base] if cand_variants else [raw, base]
    clean_tails = []
    for v in tails:
        vv = re.sub(r"/+", "/", v.strip("/").lower())
        if vv.startswith("images/"):
            vv = vv[len("images/") :]
        for L in ("en", "es", "fr"):
            if vv.startswith(f"{L}/"):
                vv = vv[len(f"{L}/") :]
            if vv.startswith(f"images-{L}/"):
                vv = vv[len(f"images-{L}/") :]
        if vv not in clean_tails:
            clean_tails.append(vv)

    cand_paths = []
    for t in clean_tails:
        for p in suff.get(t, []):
            pp = Path(p)
            if pp.exists():
                cand_paths.append(pp)

    if cand_paths:
        lang2, code2, serie2, _ = _extract_ctx(raw)
        lang_use = (lang2 or lang)
        best = sorted(
            cand_paths,
            key=lambda p: _rank_candidate(p, lang_use, code2, serie2),
            reverse=True,
        )[0]
        return best

    # 3) recherche contextuelle
    lang2, code, serie, base2 = _extract_ctx(raw)
    ctx = _contextual_search(roots, lang2 or lang, code, serie, base2 or base)
    if ctx and ctx.exists():
        return ctx

    return None

# ---------- routes ----------
@media_bp.get("/aon/<path:relpath>")
def serve_media(relpath: str):
    fp = _find_media_on_disk(relpath)
    if not fp:
        abort(404)
    mime = mimetypes.guess_type(fp.name)[0]
    resp = send_file(fp, mimetype=mime)
    # cache agressif (les assets ne changent pas)
    resp.cache_control.public = True
    resp.cache_control.max_age = int(timedelta(days=365).total_seconds())
    resp.cache_control.immutable = True
    return resp

# debug: variantes directes essayées
@media_bp.get("/aon/debug/media/direct")
def media_debug_direct():
    rel = request.args.get("rel", "")
    lang = (flask_session.get("lang") or "en").lower()
    raw = _strip_qf(rel.replace("\\", "/").lstrip("/")).removeprefix("file:").removeprefix("./")
    raw = _collapse(raw)
    variants = [raw]
    if not raw.startswith((f"{lang}/", f"images-{lang}/")):
        variants += [f"{lang}/{raw}", f"images-{lang}/{raw}"]
    if raw.startswith("images/"):
        variants.append(raw[len("images/") :])
    ext = Path(raw).suffix.lower()
    MEDIA_DIRS_BY_EXT = {
        ".jpg": ["jpeg", "jpg"],
        ".jpeg": ["jpeg", "jpg"],
        ".png": ["png"],
        ".gif": ["gif"],
        ".svg": ["svg"],
        ".pdf": ["pdf"],
        ".webp": ["webp"],
    }
    types = MEDIA_DIRS_BY_EXT.get(ext, [])
    first = (raw.split("/", 1) + [""])[0].lower()
    if first not in {"gif", "png", "jpeg", "jpg", "svg", "pdf", "webp"} and types:
        for t in types:
            variants += [f"{t}/{raw}", f"{lang}/{t}/{raw}", f"images-{lang}/{t}/{raw}"]
    seen = set()
    variants = [v for v in ( _collapse(v.strip("/")) for v in variants ) if not (v in seen or seen.add(v))]
    roots = [str(p) for p in current_app.config.get("AON_IMAGE_DIRS", [])]
    return jsonify({"lang": lang, "variants": variants, "roots": roots})

# debug: suffix index
@media_bp.get("/aon/debug/media/suffix")
def media_debug_suffix():
    rel = request.args.get("rel", "")
    lang = (flask_session.get("lang") or "en").lower()
    suff = current_app.config.get("MEDIA_SUFFIX_INDEX", {})
    base = Path(rel).name.lower()
    keys = [rel, base]
    out = {}
    for k in keys:
        kk = re.sub(r"/+", "/", k.strip("/").lower())
        out[kk] = suff.get(kk, [])
    return jsonify({"lang": lang, "keys": out})
