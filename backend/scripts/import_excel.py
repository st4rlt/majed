"""Import the AFI tender Excel into data/majed.db.

  .\\.venv\\Scripts\\python -X utf8 -m scripts.import_excel "..\\docs\\as .xlsx"
"""
import sys
import warnings
from pathlib import Path

from app.db import create_all, new_session
from app.excel_import import import_workbook
from app.rules import seed_rules

warnings.filterwarnings("ignore", module="openpyxl")


def main() -> None:
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "../docs/as .xlsx")
    create_all()
    with new_session() as db:
        seed_rules(db)
        res = import_workbook(db, path)
    print(f"import #{res.run_id} — snapshot {res.snapshot_date}: {res.counts()}")
    print(f"{len(res.warnings)} warnings")
    for w in res.warnings[:15]:
        print("  -", w)


if __name__ == "__main__":
    main()
