
import re
import sys
from pathlib import Path
from bs4 import BeautifulSoup
from lxml import etree
from db import Book, Section, Link, make_session
import config

LANG = sys.argv[1] if len(sys.argv) > 1 else "en"
if LANG not in config.AON_XML_DIRS:
    raise SystemExit(f"Langue '{LANG}' inconnue. Dirs dispo: {list(config.AON_XML_DIRS.keys())}")

xml_dir: Path = config.AON_XML_DIRS[LANG]
print(f"Import des fichiers XML pour la langue '{LANG}' depuis {xml_dir}")

def element_to_html(elem):
    html_str = etree.tostring(elem, encoding="unicode", method="html")
    soup = BeautifulSoup(html_str, "html.parser")
    for tag in soup.select("script, style, hr"):
        tag.decompose()
    return str(soup)

ANCHOR_PATTERNS = [
    re.compile(r"#?(\d+)$"),
    re.compile(r"section[-_]?(\d+)$", re.I),
    re.compile(r"sect(?:ion)?[-_]?(\d+)$", re.I),
]

def find_first_text(elem, xpaths):
    for xp in xpaths:
        res = elem.xpath(xp)
        if res:
            if isinstance(res[0], etree._Element):
                return "".join(res[0].itertext()).strip()
            return str(res[0]).strip()
    return None

def guess_section_number(elem):
    for k in ("number","n","id","{http://www.w3.org/XML/1998/namespace}id","xml:id"):
        v = elem.get(k)
        if v:
            m = re.search(r"(\d+)", v)
            if m: return m.group(1)
    head = elem.find('.//head')
    if head is not None:
        m = re.search(r"(\d+)", "".join(head.itertext()))
        if m: return m.group(1)
    tagname = etree.QName(elem.tag).localname.lower()
    if tagname.startswith('sect') or tagname.startswith('section'):
        m = re.search(r"(\d+)", tagname)
        if m: return m.group(1)
    return None

def extract_links(section_elem):
    links = []
    for a in section_elem.xpath(".//a[@href]"):
        href = a.get("href","" ).strip()
        label = "".join(a.itertext()).strip() or None
        target_num = None
        for pat in ANCHOR_PATTERNS:
            m = pat.search(href)
            if m: target_num = m.group(1); break
        if not target_num:
            for attrib in ("data-section","linkend","linkref","ref"):
                if a.get(attrib):
                    m = re.search(r"(\d+)", a.get(attrib))
                    if m: target_num = m.group(1); break
        if target_num:
            links.append((target_num, label))
    for ch in section_elem.xpath(".//choice[@idref]"):
        idref = ch.get("idref","" )
        m = re.search(r"(\d+)", idref)
        if m:
            label = "".join(ch.itertext()).strip() or None
            links.append((m.group(1), label))
    return links

def parse_book(xml_path: Path):
    parser = etree.XMLParser(recover=True, remove_blank_text=True, ns_clean=True)
    tree = etree.parse(str(xml_path), parser)
    root = tree.getroot()
    title = find_first_text(root, [
        ".//book//title", ".//title", ".//head/title", ".//teiHeader//title", ".//front//title",
    ]) or xml_path.stem
    # optional title page
    title_html = None
    tnodes = root.xpath("//*[local-name()='front' or @type='title' or contains(concat(' ', normalize-space(@class), ' '), ' title ')]")
    if tnodes: title_html = element_to_html(tnodes[0])

    x1 = root.xpath("//*[local-name()='section' and contains(concat(' ', normalize-space(@class), ' '), ' numbered ')]")
    x2 = root.xpath("//*[local-name()='div' and (@type='section' or contains(concat(' ', normalize-space(@class), ' '), ' numbered '))]")
    x3 = root.xpath("//*[ (starts-with(local-name(), 'sect') or local-name()='section') and (@n or @id or @*[local-name()='id']) ]")

    seen, section_candidates = set(), []
    for lst in (x1, x2, x3):
        for el in lst:
            if id(el) not in seen:
                seen.add(id(el)); section_candidates.append(el)
    return title, title_html, section_candidates

def main():
    # import_xml.py (main)
    print(f"[DB] Using {config.SQLITE_PATH}")

    # Always use instance/books.db
    dbp = Path(__file__).parent / "instance" / "books.db"
    dbp.parent.mkdir(parents=True, exist_ok=True)
    session = make_session(config.SQLITE_PATH)
    print(f"[DB] Using {config.SQLITE_PATH}")


    xml_files = sorted(xml_dir.glob("*.xml"))
    if not xml_files:
        raise SystemExit(f"Aucun XML dans: {xml_dir}")
    for xml_path in xml_files:
        code = xml_path.stem
        print(f"==> Import {code}")
        title, title_html, section_elems = parse_book(xml_path)
        print(f"   {len(section_elems)} sections détectées dans le XML brut")

        book = session.query(Book).filter_by(code=code, language=LANG).one_or_none()
        if not book:
            book = Book(code=code, title=title, language=LANG)
            session.add(book); session.flush()
        else:
            book.title = book.title or title

        # wipe/replace
        session.query(Link).filter(
            Link.from_section_id.in_(session.query(Section.id).filter(Section.book_id==book.id))
        ).delete(synchronize_session=False)
        session.query(Section).filter(Section.book_id==book.id).delete(synchronize_session=False)
        session.flush()

        if title_html:
            session.add(Section(book_id=book.id, number="title", title=book.title, content_html=title_html))

        nb_kept, seen_numbers = 0, set()
        for s in section_elems:
            number = guess_section_number(s)
            if not number or number in seen_numbers: continue
            seen_numbers.add(number)

            content_html = element_to_html(s)  # keep <choice> for inline rendering

            section_row = Section(book_id=book.id, number=str(number), content_html=content_html)
            session.add(section_row); session.flush()

            for to_num, label in extract_links(s):
                session.add(Link(from_section_id=section_row.id, to_section_number=str(to_num), label=label))
            nb_kept += 1

        session.commit()
        print(f"   {nb_kept} sections importées pour {code}")

    print("Import terminé ✅")

if __name__ == "__main__":
    # import_xml.py (main)
    main()
