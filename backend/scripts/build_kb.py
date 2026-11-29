"""Load the legal knowledge base and build the search index.

  1. decree 2014-1039 (data/ PDF) -> one legal_doc per article (REGLEMENTAIRE, NON_CONFIRME: original text)
  2. AFI spec (docs/ .doc)        -> one legal_doc per section (INTERNE_AFI, "document de cadrage")
  3. ONMP / HAICOP guides (data/ONMP/*.pdf, downloaded by hand) -> one legal_doc per guide (DOCTRINE_ONMP),
     cited by page; PDFs without usable text are skipped and listed (need OCR)
  4. search index over PUBLISHED rows only

Rows are DRAFT unless a SUPER_ADMIN account is given with --by: that person publishes them (audited).

Run from backend/:
  .\\.venv\\Scripts\\python -X utf8 -m scripts.build_kb --by admin@afi.tn
"""
import argparse
import sys
import time

from sqlalchemy import select

from app.db import create_all, new_session
from app.enums import Role
from app.legal_import import load_decree, load_onmp, load_spec
from app.legal_search import build_index
from app.models import User


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--by", help="e-mail of the SUPER_ADMIN who publishes the imported texts")
    args = ap.parse_args()
    create_all()
    with new_session() as db:
        user = None
        if args.by:
            user = db.scalar(select(User).where(User.email == args.by.strip().lower()))
            if user is None or user.role != Role.SUPER_ADMIN or not user.active:
                sys.exit(f"{args.by}: not an active SUPER_ADMIN account")
        uid, publish = (user.id if user else None), user is not None
        t0 = time.time()
        print("decree:", load_decree(db, uid, publish))
        print("spec:", load_spec(db, uid, publish))
        onmp = load_onmp(db, uid, publish)
        print("ONMP guides:", [(x["file"], x["pages"]) for x in onmp["loaded"]])
        for x in onmp["skipped"]:
            print("  SKIPPED (needs OCR):", x["file"])
        n = build_index(db)
        print(f"index: {n} passages from published sources ({time.time() - t0:.0f}s)")
        if not publish:
            print("texts stored as DRAFT (not searchable): rerun with --by <super admin e-mail> to publish")


if __name__ == "__main__":
    main()
