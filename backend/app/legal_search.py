"""Legal search over PUBLISHED legal_doc rows (decree articles, AFI spec, later ONMP pages).

Hybrid = BM25 * keyword_weight + multilingual-e5 * semantic_weight (Dalila tools/knowledge.py).
Every hit carries its citation: text, article, version, rank, status, so an answer can always say
"Décret 2014-1039, art. 72 (texte initial ...)". Only PUBLISHED rows are indexed: a draft is never cited.

Index files (settings.index_dir, gitignored): legal_rows.json + legal_emb.npy, built by scripts/build_kb.py.
Also exact article lookup ("art. 72") without the index, straight from the database.

CONTRACT:
    search_legal(query, k=5) -> list[LegalHit]   never raises; [] when nothing is relevant
    get_article(number)      -> LegalHit | None  decree article by number
"""
import json
import logging
import re
import threading
import unicodedata
from pathlib import Path
from typing import Optional, TypedDict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.enums import PublishStatus, SourceRank
from app.models import LegalDoc

log = logging.getLogger(__name__)

WINDOW, OVERLAP = 1000, 150
STRONG_SEMANTIC = 0.85
ARTICLE_BOOST = 0.3  # when the question names the article ("article 72")
# Hierarchy of sources (spec §II): the regulation first, then ONMP doctrine, then internal / contract documents
RANK_BOOST = {"REGLEMENTAIRE": 0.08, "DOCTRINE_ONMP": 0.04, "INTERNE_AFI": 0.0, "CONTRACTUEL": 0.0}
STOPWORDS = {"le", "la", "les", "de", "des", "du", "un", "une", "et", "en", "a", "au", "aux", "pour", "dans", "par",
             "sur", "avec", "est", "que", "qui", "quel", "quelle", "quels", "quelles", "ce", "ces", "il", "elle",
             "on", "je", "vous", "nous", "mon", "ma", "mes", "ou", "the", "of", "to", "and", "is", "what", "how"}
# Words people use vs words of the decree ("seuil" never appears in art. 50: "valeur estimée de la commande")
SYNONYMS = {r"\bseuils?\b": "valeur estimée de la commande toutes taxes comprises dinars",
            r"\bTTC\b": "toutes taxes comprises"}


def expand_query(query: str) -> str:
    extra = [v for k, v in SYNONYMS.items() if re.search(k, query, re.I)]
    return f"{query} {' '.join(extra)}" if extra else query


_ART_Q = re.compile(r"\b(?:art(?:icle)?\.?|الفصل|فصل)\s*(\d{1,3})\b", re.I)


class LegalHit(TypedDict):
    doc_id: int
    text: str
    score: float
    title: str
    ref: str
    article: Optional[str]
    page: Optional[int]
    version: str
    rank: str
    status: str
    url: Optional[str]
    file: Optional[str]
    citation: str


def citation(d: LegalDoc) -> str:
    """'Décret 2014-1039, art. 72 — texte initial, JORT n° 22 du 18/03/2014 (...)' """
    return f"{d.title} — {d.version}"


def tokenize(text: str) -> list[str]:
    text = unicodedata.normalize("NFD", text.lower())
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return [w for w in re.findall(r"\w+", text) if len(w) > 1 and w not in STOPWORDS]


def windows(body: str, size: int = WINDOW, overlap: int = OVERLAP) -> list[str]:
    body = re.sub(r"\s+", " ", body).strip()
    if len(body) <= size:
        return [body] if body else []
    out, start = [], 0
    while start < len(body):
        end = min(len(body), start + size)
        if end < len(body):
            cut = max(body.rfind(". ", start, end), body.rfind(" ", start, end))
            end = cut + 1 if cut > start + size // 2 else end
        out.append(body[start:end].strip())
        if end >= len(body):
            break
        start = end - overlap
    return out


def article_number(article: Optional[str]) -> Optional[int]:
    m = re.match(r"art\.\s*(\d+)", article or "")
    return int(m.group(1)) if m else None


def index_rows(db: Session) -> list[dict]:
    """Passages of every PUBLISHED source, with citation metadata."""
    rows = []
    docs = db.scalars(select(LegalDoc).where(LegalDoc.publish_status == PublishStatus.PUBLISHED)
                      .order_by(LegalDoc.id))
    for d in docs:
        text = d.text or ""
        # PDFs kept with page breaks (\f, the ONMP guides) are cited by page; other texts as a whole
        pages = list(enumerate(text.split("\f"), 1)) if "\f" in text else [(None, text)]
        for page, body in pages:
            if page is not None and (len(body) < 80 or len(re.findall(r"\.{5,}", body)) >= 3):
                continue  # blank page or table of contents
            where = f", p. {page}" if page else ""
            for i, w in enumerate(windows(body)):
                rows.append({"doc_id": d.id, "part": i, "page": page, "title": d.title, "ref": d.ref,
                             "article": d.article,
                             "article_no": article_number(d.article) if d.rank == SourceRank.REGLEMENTAIRE else None,
                             "version": d.version, "rank": d.rank.value, "status": d.status.value, "url": d.url,
                             "file": (f"{d.file}#page={page}" if page and d.file else d.file),
                             "citation": f"{d.title}{where} — {d.version}",
                             "index_text": f"{d.title}: {w}", "text": w})
    return rows


def build_index(db: Session) -> int:
    import numpy as np
    from sentence_transformers import SentenceTransformer

    rows = index_rows(db)
    model = SentenceTransformer(get_settings().embedding_model)
    emb = model.encode(["passage: " + r["index_text"] for r in rows], normalize_embeddings=True, batch_size=16,
                       show_progress_bar=False)
    out = Path(get_settings().index_dir)
    out.mkdir(parents=True, exist_ok=True)
    np.save(out / "legal_emb.npy", np.asarray(emb, dtype=np.float32))
    (out / "legal_rows.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    reset()
    return len(rows)


def _hit(r: dict, score: float) -> LegalHit:
    return LegalHit(doc_id=r["doc_id"], text=r["text"][:1000], score=round(float(score), 3), title=r["title"],
                    ref=r["ref"], article=r["article"], page=r.get("page"), version=r["version"], rank=r["rank"], status=r["status"],
                    url=r["url"], file=r["file"], citation=r["citation"])


class _Index:
    def __init__(self, folder: Path) -> None:
        import numpy as np
        from rank_bm25 import BM25Okapi
        from sentence_transformers import SentenceTransformer

        self.np = np
        self.rows: list[dict] = json.loads((folder / "legal_rows.json").read_text(encoding="utf-8"))
        self.emb = np.load(folder / "legal_emb.npy")
        self.bm25 = BM25Okapi([tokenize(r["index_text"]) for r in self.rows])
        self.art = np.array([r["article_no"] or -1 for r in self.rows])
        self.rank_boost = np.array([RANK_BOOST.get(r["rank"], 0.0) for r in self.rows])
        self.model = SentenceTransformer(get_settings().embedding_model)

    @staticmethod
    def _norm(np, x):
        lo, hi = x.min(), x.max()
        return np.zeros_like(x) if hi - lo == 0 else (x - lo) / (hi - lo)

    def search(self, query: str, k: int) -> list[LegalHit]:
        np, s = self.np, get_settings()
        query = expand_query(query)
        sem = self.emb @ self.model.encode("query: " + query, normalize_embeddings=True)
        kw = np.asarray(self.bm25.get_scores(tokenize(query)))
        final = s.semantic_weight * self._norm(np, sem) + s.keyword_weight * self._norm(np, kw) + self.rank_boost
        named = {int(n) for n in _ART_Q.findall(query)}
        if named:
            final = final + np.where(np.isin(self.art, list(named)), ARTICLE_BOOST, 0.0)
        hits, seen = [], set()
        for i in np.argsort(final)[::-1]:
            r = self.rows[i]
            asked = r["article_no"] in named  # the article the user named is always relevant
            if not asked and (sem[i] < s.min_semantic_score or (kw[i] <= 0 and sem[i] < STRONG_SEMANTIC)):
                continue
            key = (r["doc_id"], r.get("page"))
            if key in seen:  # one passage per article (or per guide page)
                continue
            seen.add(key)
            hits.append(_hit(r, final[i]))
            if len(hits) >= k:
                break
        return hits


_index: Optional[_Index] = None
_lock = threading.Lock()
_failed = False


def reset() -> None:
    global _index, _failed
    with _lock:
        _index, _failed = None, False


def _get() -> Optional[_Index]:
    global _index, _failed
    if _index is None and not _failed:
        with _lock:
            if _index is None and not _failed:
                folder = Path(get_settings().index_dir)
                try:
                    _index = _Index(folder)
                    log.info("legal index loaded: %d passages", len(_index.rows))
                except FileNotFoundError:
                    _failed = True
                    log.warning("no legal index in %s: run scripts/build_kb.py", folder)
                except Exception:
                    _failed = True
                    log.exception("legal index failed to load")
    return _index


def warm_up() -> None:
    threading.Thread(target=_get, daemon=True).start()


def search_legal(query: str, k: int = 5) -> list[LegalHit]:
    try:
        idx = _get()
        return idx.search(query, k) if idx and query.strip() else []
    except Exception:
        log.exception("search_legal failed")
        return []


def get_article(db: Session, number: int) -> Optional[LegalHit]:
    """Exact decree article (published only), without the search index."""
    label = "art. 1 (premier)" if number == 1 else f"art. {number}"
    d = db.scalar(select(LegalDoc).where(LegalDoc.rank == SourceRank.REGLEMENTAIRE, LegalDoc.article == label,
                                         LegalDoc.publish_status == PublishStatus.PUBLISHED))
    if d is None:
        return None
    return LegalHit(doc_id=d.id, text=(d.text or "")[:4000], score=1.0, title=d.title, ref=d.ref, article=d.article,
                    page=None,
                    version=d.version, rank=d.rank.value, status=d.status.value, url=d.url, file=d.file,
                    citation=citation(d))
