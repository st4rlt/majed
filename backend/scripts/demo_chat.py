"""Rehearse the demo chat questions with the real model, WITHOUT touching data/majed.db.

Copies the real database to a temporary folder, marks the legal texts as published in the copy only (so the
chat can cite them even before the Super Admin publishes the real ones), builds a search index there, then
asks the demo questions (step 6 of docs/MAJED_PLAN_4H.md) and prints answer, labels, language and sources.

Run from backend/ (needs OPENROUTER_API_KEY in .env; the first run builds the index, about 1-2 minutes):
  .\\.venv\\Scripts\\python -X utf8 -m scripts.demo_chat [--keep DIR]
"""
import argparse
import asyncio
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
QUESTIONS = [
    "Quels appels d'offres sont en retard ?",
    "Un marché de travaux de 450 000 DT TTC peut-il passer en procédure simplifiée ?",
    "marché travaux b 450 alf dinar TTC, ynajem yet3adda b procédure simplifiée ?",
    "Quelles déclarations attendent l'approbation ?",
    "Quel est le délai pour l'avis de la commission des marchés ?",
    "Le délai de 15 jours pour l'évaluation est-il légal ?",
    "i want to buy 50 pc",
    "Je veux acheter 50 PC à 2 500 DT TTC l'unité : quelle procédure ?",
    "nheb nechri 10 imprimantes, prix 1 200 dinars TTC el wa7da",
]
if "--purchase" in sys.argv:
    QUESTIONS = QUESTIONS[-3:]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", help="folder for the DB copy + index (reused next time); default: a temp folder")
    ap.add_argument("--purchase", action="store_true", help="only the purchase questions")
    args = ap.parse_args()
    work = Path(args.keep) if args.keep else Path(tempfile.mkdtemp(prefix="majed-demo-"))
    work.mkdir(parents=True, exist_ok=True)
    src = REPO / "data" / "majed.db"
    if not src.exists():
        sys.exit("data/majed.db not found: import the Excel first (scripts.import_excel)")
    shutil.copy2(src, work / "demo.db")
    os.environ["DB_PATH"] = str(work / "demo.db")  # before the app is imported
    os.environ["INDEX_DIR"] = str(work / "index")

    from sqlalchemy import update

    from agent.graph import run_chat
    from app import legal_search
    from app.db import new_session
    from app.enums import PublishStatus
    from app.models import LegalDoc

    with new_session() as db:
        db.execute(update(LegalDoc).values(publish_status=PublishStatus.PUBLISHED))  # in the copy only
        db.commit()
        if not (work / "index" / "legal_rows.json").exists():
            t = time.time()
            print(f"index: {legal_search.build_index(db)} passages ({time.time() - t:.0f}s)")
    legal_search.reset()

    for q in QUESTIONS:
        t = time.time()
        r = asyncio.run(run_chat(q, [], {"id": None, "role": "ADMIN_DG"}))
        print("=" * 100)
        print(f"Q: {q} ({time.time() - t:.1f}s)")
        print(r["message"])
        print(f"labels: {r['labels']} | success: {r['success']} | lang: {r['lang']}")
        print("sources:", [s["ref"] for s in r["sources"]])
    print(f"\n(copy and index in {work})")


if __name__ == "__main__":
    main()
