"""Load the decree PDF into legal_doc, one row per article (spec §IV: cite text, article and version).

Source: data/Décret-2014_1039-13-03-2014.pdf (JORT n° 22 of 18/03/2014). The PDF also holds other JORT items:
we keep only the text between "Décret n° 2014-1039 du 13 mars 2014" and its signature "Tunis, le 13 mars 2014".
Article heads ("Article premier -", "Art. 52 -") are accepted only in order, so a reference such as
"l'article 41" inside a sentence is never taken for a new article.

The text is the ORIGINAL version (2018-416 amendments not applied): status NON_CONFIRME until the consolidated
version is loaded. Rows are created as DRAFT unless a SUPER_ADMIN publishes them (scripts/build_kb.py --by).
"""
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import audit
from app.config import REPO_ROOT
from app.enums import PublishStatus, SourceRank, SourceStatus
from app.models import LegalDoc

DECREE_PDF = REPO_ROOT / "data" / "Décret-2014_1039-13-03-2014.pdf"
DECREE_REF = "Décret n° 2014-1039 du 13 mars 2014, portant réglementation des marchés publics"
DECREE_VERSION = "texte initial, JORT n° 22 du 18/03/2014 (modifications 2018-416 non intégrées)"
START = "Décret n° 2014-1039 du 13 mars 2014"
END = "Tunis, le 13 mars 2014"

_NOISE = re.compile(r"^(Page \d+|N° 22|Journal Officiel de la République Tunisienne\s*[—-].*)$")
_HEAD = re.compile(r"(?:(?<=\s)|^)(Article premier|Art\.\s*(\d+))\s*\.?\s*(?:[-–]\s*|(?=[A-ZÀ-Ý]))")  # "Art. 52 Les marchés"
_TITLE = re.compile(r"^(TITRE\s+\w+|Chapitre\s+\w+|Section\s+\d+\s*[-–].*)$")


@dataclass
class Article:
    number: int
    text: str
    page: Optional[int]
    heading: str  # "Section 4 - Les marchés à procédure simplifiée"


def pdf_text(path: Path) -> str:
    exe = shutil.which("pdftotext")
    if not exe:
        raise RuntimeError("pdftotext introuvable (poppler)")
    out = subprocess.run([exe, "-enc", "UTF-8", str(path), "-"], capture_output=True, check=True)
    return out.stdout.decode("utf-8")


def split_articles(raw: str) -> list[Article]:
    start = raw.index(START)
    end = raw.index(END, start)
    lines, page, pages = [], None, []
    heading, headings = "", []
    for line in raw[start:end].splitlines():
        s = line.strip()
        m = re.match(r"^Page (\d+)$", s)
        if m:
            page = int(m.group(1))
        if not s or _NOISE.match(s):
            continue
        if _TITLE.match(s):
            heading = s
        lines.append(s)
        pages.append(page)
        headings.append(heading)

    text = ""
    offsets = []  # (char offset in text, page, heading) per line
    for s, p, hd in zip(lines, pages, headings):
        offsets.append((len(text), p, hd))
        text += s + "\n"

    def at(pos: int) -> tuple[Optional[int], str]:
        p, hd = None, ""
        for off, pp, hh in offsets:
            if off > pos:
                break
            p, hd = pp, hh
        return p, hd

    heads = []
    expected = 1
    for m in _HEAD.finditer(text):
        n = 1 if m.group(1) == "Article premier" else int(m.group(2))
        if n == expected:
            heads.append((n, m.start(), m.end()))
            expected += 1
    out = []
    for i, (n, s, e) in enumerate(heads):
        stop = heads[i + 1][1] if i + 1 < len(heads) else len(text)
        body = re.sub(r"\s+", " ", text[e:stop]).strip()
        body = _strip_trailing_title(body)
        page, hd = at(s)
        out.append(Article(number=n, text=body, page=page, heading=hd))
    return out


_TRAIL = re.compile(r"\s(?:TITRE\s+[IVX]+|TITRE PREMIER|Chapitre\s+(?:premier|\d+)|Section\s+\d+\s*[-–]|"
                    r"Sous-section\s+\d+)")


def _strip_trailing_title(body: str) -> str:
    """Remove the title of the next chapter / section that pdftotext glued to the end of the article."""
    m = _TRAIL.search(body, max(0, len(body) - 200))
    return body[:m.start()].rstrip() if m else body


def article_label(n: int) -> str:
    return "art. 1 (premier)" if n == 1 else f"art. {n}"


def load_decree(db: Session, user_id: Optional[int], publish: bool, path: Path = DECREE_PDF) -> dict:
    """Upsert one legal_doc per article. Never overwrites a row a SUPER_ADMIN has changed the status of."""
    arts = split_articles(pdf_text(path))
    created = updated = 0
    for a in arts:
        label = article_label(a.number)
        d = db.scalar(select(LegalDoc).where(LegalDoc.ref == DECREE_REF, LegalDoc.article == label))
        if d is None:
            d = LegalDoc(ref=DECREE_REF, article=label, rank=SourceRank.REGLEMENTAIRE,
                         status=SourceStatus.NON_CONFIRME, publish_status=PublishStatus.DRAFT)
            db.add(d)
            created += 1
        elif d.text != a.text:
            updated += 1
        d.title = f"Décret 2014-1039, {label}"
        d.version = DECREE_VERSION
        d.file = f"data/{path.name}" + (f"#page={a.page}" if a.page else "")
        d.text = a.text
        if publish and d.publish_status == PublishStatus.DRAFT:
            d.publish_status, d.validated_by = PublishStatus.PUBLISHED, user_id
    db.flush()
    audit(db, user_id, "kb.import_decree", "legal_doc", None,
          after={"file": path.name, "articles": len(arts), "created": created, "updated": updated,
                 "published": publish})
    db.commit()
    return {"articles": len(arts), "created": created, "updated": updated}


# ---------- AFI spec (document de cadrage, INTERNE_AFI) ----------

SPEC_DOC = REPO_ROOT / "docs" / "CC_AFI_assistant AI vérifiée.doc"
SPEC_REF = "Cahier des charges AFI — assistant IA vérifiée (document de cadrage)"
SPEC_VERSION = "version du 16/11/2026 (document interne, non réglementaire)"
_SECTION = re.compile(r"^([IVX]+)\.\s+(\S.*)$", re.M)


def doc_text(path: Path) -> str:
    exe = shutil.which("antiword")
    if not exe:
        raise RuntimeError("antiword introuvable")
    out = subprocess.run([exe, "-m", "UTF-8.txt", "-w", "0", str(path)], capture_output=True, check=True)
    return out.stdout.decode("utf-8")


def split_spec(raw: str) -> list[tuple[str, str, str]]:
    """[(roman, title, body)] for the top-level sections "I. Objet ...", "II. ..." ."""
    heads = list(_SECTION.finditer(raw))
    out = []
    for i, m in enumerate(heads):
        stop = heads[i + 1].start() if i + 1 < len(heads) else len(raw)
        body = re.sub(r"[ \t]+", " ", raw[m.end():stop]).strip()
        if body:
            out.append((m.group(1), m.group(2).strip(), body))
    return out


def load_spec(db: Session, user_id: Optional[int], publish: bool, path: Path = SPEC_DOC) -> dict:
    sections = split_spec(doc_text(path))
    created = 0
    for roman, title, body in sections:
        label = f"§ {roman}"
        d = db.scalar(select(LegalDoc).where(LegalDoc.ref == SPEC_REF, LegalDoc.article == label))
        if d is None:
            d = LegalDoc(ref=SPEC_REF, article=label, rank=SourceRank.INTERNE_AFI, status=SourceStatus.NON_CONFIRME,
                         publish_status=PublishStatus.DRAFT)
            db.add(d)
            created += 1
        d.title = f"Cahier des charges AFI, {label} — {title}"[:300]
        d.version = SPEC_VERSION
        d.file = f"docs/{path.name}"
        d.text = body
        if publish and d.publish_status == PublishStatus.DRAFT:
            d.publish_status, d.validated_by = PublishStatus.PUBLISHED, user_id
    db.flush()
    audit(db, user_id, "kb.import_spec", "legal_doc", None,
          after={"file": path.name, "sections": len(sections), "created": created, "published": publish})
    db.commit()
    return {"sections": len(sections), "created": created}
