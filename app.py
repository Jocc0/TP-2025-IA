# app.py
from __future__ import annotations
import re, os
from pathlib import Path
from urllib.parse import quote

from flask import (
    Flask, render_template, abort, redirect, url_for, request,
    session as flask_session, jsonify, send_file
)
from sqlalchemy import select, asc, func, cast, Integer

# ⚠️ n'importe QUE les modèles existants chez toi.
# Si tes modèles Hero/Discipline/Item/Inventory n'existent pas, commente-les.
from db import make_session, Book, Section, Link  # , Hero, Discipline, Item, Inventory

import config
from asset_index import build_asset_index
from app_media import media_bp

from bs4 import BeautifulSoup
import mimetypes


# -------------------------------
# Utilitaires i18n simples
# -------------------------------
def _texts(lang: str) -> dict:
    L = (lang or "en").lower()
    return {
        "en": {"library":"Library","hero":"Hero","new_game":"New game","title":"Title","section":"Section","roll":"Roll a number","not_playable":"Not playable","no_books":"No books for this language","site_title":"Lone Wolf"},
        "fr": {"library":"Bibliothèque","hero":"Héros","new_game":"Nouvelle partie","title":"Titre","section":"Section","roll":"Tirer un nombre","not_playable":"Non jouable","no_books":"Aucun livre pour cette langue","site_title":"Le Loup Solitaire"},
        "es": {"library":"Biblioteca","hero":"Héroe","new_game":"Nueva partida","title":"Título","section":"Sección","roll":"Tirar un número","not_playable":"No jugable","no_books":"No hay libros para este idioma","site_title":"El Lobo Solitario"},
    }.get(L, {})


# -------------------------------
# Réécriture HTML des sections
# -------------------------------
def rewrite_media_urls(html: str) -> str:
    """
    1) Réécrit les src/href/data relatifs -> /aon/...
    2) Convertit <graphic>/<figure>/<media> en <img>/<object>
    3) Inline les <a href="...gif|png|jpg|svg|pdf"> en <img>/<object>
    4) Retire <hr> parasites
    """
    soup = BeautifulSoup(html or "", "html.parser")

    def rewrite_attr(tag, attr):
        if not tag.has_attr(attr):
            return
        val = tag.get(attr, "")
        # on ignore http(s) absolu, /aon/, ancres
        if not val or val.startswith(("http://", "https://", "/aon/", "#")):
            return
        tag[attr] = "/aon/" + quote(val.lstrip("/"))

    # 1) balises directes
    for img in soup.find_all("img"):
        rewrite_attr(img, "src")
        img["loading"] = img.get("loading", "lazy")
        img["decoding"] = img.get("decoding", "async")
        img["class"] = (img.get("class", []) + ["illustration"])

    for obj in soup.find_all("object"):
        rewrite_attr(obj, "data")

    for emb in soup.find_all("embed"):
        rewrite_attr(emb, "src")

    for image in soup.find_all("image"):  # SVG
        if image.has_attr("href"):
            rewrite_attr(image, "href")
        if image.has_attr("xlink:href"):
            rewrite_attr(image, "xlink:href")

    # nettoyage
    for hr in soup.find_all("hr"):
        hr.decompose()

    # 2) TEI-like -> <img>/<object>
    for g in soup.find_all(["graphic", "figure", "media"]):
        url = g.get("url") or g.get("src") or g.get("href")
        if not url:
            child = g.find("graphic")
            if child:
                url = child.get("url") or child.get("src")
        if not url:
            continue
        local = "/aon/" + quote(url.lstrip("/"))
        low = url.lower()
        if low.endswith((".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg")):
            img = soup.new_tag("img", src=local)
            img["class"] = (g.get("class", []) + ["illustration"])
            img["loading"] = "lazy"
            img["decoding"] = "async"
            g.replace_with(img)
        elif low.endswith(".pdf"):
            obj = soup.new_tag("object", data=local, type="application/pdf")
            obj["class"] = (g.get("class", []) + ["illustration", "pdf"])
            fb = soup.new_tag("a", href=local)
            fb.string = g.get_text(strip=True) or "Open PDF"
            obj.append(fb)
            g.replace_with(obj)

    # 3) <a href="*.gif|*.png|*.jpg|*.svg|*.pdf"> -> inline
    MEDIA_EXTS = (".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".pdf")
    for a in list(soup.find_all("a")):
        href = a.get("href", "")
        if not href or href.startswith("#"):
            continue
        low = href.lower()
        if not any(low.endswith(ext) for ext in MEDIA_EXTS):
            continue

        # si ce n'est pas déjà /aon/... on préfixe
        local = href if href.startswith("/aon/") else ("/aon/" + quote(href.lstrip("/")))

        if low.endswith((".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg")):
            img = soup.new_tag("img", src=local)
            img["class"] = (a.get("class", []) + ["illustration"])
            img["loading"] = "lazy"
            img["decoding"] = "async"
            a.replace_with(img)
        else:
            obj = soup.new_tag("object", data=local, type="application/pdf")
            obj["class"] = (a.get("class", []) + ["illustration", "pdf"])
            fb = soup.new_tag("a", href=local)
            fb.string = a.get_text(strip=True) or "Open PDF"
            obj.append(fb)
            a.replace_with(obj)

    return str(soup)

def prepare_section(html: str, book_code: str) -> str:
        html = rewrite_media_urls(html)
        soup = BeautifulSoup(html or "", "html.parser")

        # <choice idref="sect275"> → lien vers section
        for ch in soup.find_all("choice"):
            idref = ch.get("idref", "")
            m = re.search(r"(\d+)", idref or "")
            if not m:
                continue
            num = m.group(1)
            text = ch.get_text(" ", strip=True) or f"Go to {num}"
            a = soup.new_tag("a",
                             href=url_for("show_section", code=book_code, number=num),
                             **{"class":"choice"})
            a.string = text
            ch.replace_with(a)

        # <a href="#123"> → route interne
        for a in soup.find_all("a"):
            href = a.get("href","")
            if href.startswith("#"):
                try:
                    num = str(int(href.lstrip("#")))
                    a["href"] = url_for("show_section", code=book_code, number=num)
                except Exception:
                    pass
        return str(soup)

# -------------------------------
# Heuristique pour afficher le dé
# -------------------------------
ROLL_HINT = re.compile(
    r"(random number|dice|roll|nombre al[ée]atoire|dé|tirer un nombre|"
    r"\b\d+\b\s*(?:or\s*less|or\s*more|under|over|moins|plus|inferior|superior))",
    re.I
)
def needs_roll(html: str) -> bool:
    return bool(ROLL_HINT.search(html or ""))


# ===================================================
# ================ FLASK FACTORY ====================
# ===================================================
def create_app():
    app = Flask(__name__, instance_relative_config=True)

    # --- Config : on force l'usage d'un chemin de fichier (évite une 2e BDD fantôme) ---
    app.config.from_object(config)
    app.config["SECRET_KEY"] = config.SECRET_KEY

    @app.context_processor
    def _texts_ctx():
        # Injecte T dans TOUTES les pages
        return {"T": _texts(current_lang())}
    
    # --- Session langue ---
    @app.before_request
    def _ensure_lang():
        if "lang" not in flask_session:
            flask_session["lang"] = config.DEFAULT_LANG

    def current_lang() -> str:
        return flask_session.get("lang", config.DEFAULT_LANG)

    # --- DB session : IMPORTANT -> passer un CHEMIN, pas une URI ---
    def db_session():
        return make_session(config.SQLITE_PATH)

    # --- Filtre Jinja + enregistrement ---
    app.add_template_filter(rewrite_media_urls, name="rewrite_media")
    app.jinja_env.filters["rewrite_media"] = rewrite_media_urls
    app.jinja_env.filters["prepare_section"] = prepare_section

    # --- Blueprint médias (/aon/...) ---
    app.register_blueprint(media_bp)

    # --- Indexation assets au démarrage (perf + résolution robuste) ---
    img_roots = [Path(p) for p in app.config.get("AON_IMAGE_DIRS", [])]
    cover_idx, media_idx, suffix_idx = build_asset_index(img_roots)
    app.config["COVER_INDEX"] = {(k[0], k[1]): str(v) for k, v in cover_idx.items()}
    app.config["MEDIA_INDEX"] = {k: str(v) for k, v in media_idx.items()}
    app.config["MEDIA_SUFFIX_INDEX"] = {k: [str(p) for p in v] for k, v in suffix_idx.items()}

    print(f"[DB] Using {config.SQLITE_PATH}")
    print(f"[ASSETS] covers={len(cover_idx)} media_by_name={len(media_idx)} suffix_keys={len(suffix_idx)}")

    # ---------------- ROUTES ----------------

    @app.get("/")
    def index():
        lang = current_lang()
        db = db_session()
        books = db.execute(select(Book).where(Book.language==lang).order_by(asc(Book.code))).scalars().all()

        # ✅ Jouable si le livre a au moins une section numérotée (comme "1")
        playable_ids = set(
            s.book_id for s in db.execute(
                select(Section).where(Section.number=="1")
            ).scalars().all()
        )

        return render_template("index.html", books=books, lang=lang, playable_ids=playable_ids)


    @app.get("/lang/<lang>")
    def set_lang(lang: str):
        if lang not in {"en", "es", "fr"}:
            abort(404)
        flask_session["lang"] = lang
        # Toujours revenir à l'accueil de la langue (évite d'être "coincé")
        return redirect(url_for("index"))

    # ------- COVERS --------
    def _find_cover(lang: str, code: str) -> Path | None:
        p = app.config.get("COVER_INDEX", {}).get((lang, code))
        if p and Path(p).exists():
            return Path(p)
        # fallback heuristique (au cas où)
        exts = [".jpg", ".jpeg", ".png", ".gif", ".webp"]
        for root in app.config.get("AON_IMAGE_DIRS", []):
            root = Path(root)
            for pat in [f"**/{code}/skins/**/cover.*", f"**/{code}/**/cover.*", f"**/{code}/front.*"]:
                for fp in root.glob(pat):
                    if fp.suffix.lower() in exts:
                        return fp
        return None

    @app.get("/cover/<lang>/<code>")
    def cover(lang: str, code: str):
        fp = _find_cover(lang, code)
        if not fp:
            # Fallback gentil → placeholder.png si tu l'as dans /static/
            return send_file(Path("static/placeholder.png"), mimetype="image/png")
        return send_file(fp, mimetype=mimetypes.guess_type(fp.name)[0])

    @app.get("/debug/cover/<lang>/<code>")
    def debug_cover(lang: str, code: str):
        pre = app.config.get("COVER_INDEX", {}).get((lang, code))
        fp = _find_cover(lang, code)
        return jsonify({
            "indexed": pre, "found": bool(fp), "path": str(fp) if fp else None,
            "roots": [str(p) for p in app.config.get("AON_IMAGE_DIRS", [])],
        })

    @app.get("/debug/media/by-name/<fname>")
    def debug_media_by_name(fname: str):
        p = app.config.get("MEDIA_INDEX", {}).get(fname.lower())
        return jsonify({"path": p})

    # ------- LIVRES / SECTIONS --------
    @app.get("/book/<code>")
    def show_book(code: str):
        lang = current_lang()
        s = db_session()
        book = s.execute(
            select(Book).where(Book.code == code, Book.language == lang)
        ).scalar_one_or_none()
        if not book:
            abort(404)

        # Tenter "title" sinon section 1
        title_sec = s.execute(
            select(Section).where(Section.book_id == book.id, Section.number == "title")
        ).scalar_one_or_none()
        if title_sec:
            # ✅ on réécrit le HTML AVANT rendu (sécurise même si le template n'applique pas le filtre)
            title_sec.content_html = rewrite_media_urls(title_sec.content_html)
            return render_template(
                "section.html", book=book, section=title_sec,
                links=[], needs_roll=needs_roll(title_sec.content_html), T=_texts(lang)
            )
        return redirect(url_for("show_section", code=code, number=1))

    @app.get("/book/<code>/section/<number>")
    def show_section(code: str, number: str):
        lang = current_lang()
        s = db_session()
        book = s.execute(
            select(Book).where(Book.code == code, Book.language == lang)
        ).scalar_one_or_none()
        if not book:
            abort(404)

        section = s.execute(
            select(Section).where(Section.book_id == book.id, Section.number == str(number))
        ).scalar_one_or_none()
        if not section:
            abort(404)

        # ✅ RÉÉCRITURE CÔTÉ VUE pour forcer l’affichage des illustrations,
        # même si le template a oublié le filtre Jinja.
        section.content_html = rewrite_media_urls(section.content_html)

        links = s.execute(select(Link).where(Link.from_section_id == section.id)).scalars().all()
        return render_template(
            "section.html", book=book, section=section, links=links,
            needs_roll=needs_roll(section.content_html), T=_texts(lang)
        )

    # ------- Dé --------
    @app.get("/roll")
    def roll():
        import secrets
        return jsonify({"roll": secrets.randbelow(10)})

    # ------- Héros (optionnel : si tes modèles existent) -------
    @app.route("/new-game", methods=["GET", "POST"])
    def new_game():
        # Si tu n'as pas de modèle Hero, commente cette route.
        return render_template("new_game.html", T=_texts(current_lang()))

    @app.get("/hero")
    def hero_view():
        # Si tu n'as pas de modèle Hero, commente cette route.
        return render_template("hero.html", T=_texts(current_lang()))

    return app


# Lancement direct (utile hors `flask run`)
if __name__ == "__main__":
    app = create_app()
    app.run(debug=True)
