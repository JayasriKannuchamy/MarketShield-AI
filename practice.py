"""Run the bundled SQLite exercises without installing a database server."""
from pathlib import Path
import sqlite3
base=Path(__file__).resolve().parent
with sqlite3.connect((base/'data/review.db').as_uri()+'?mode=ro',uri=True) as db:
    for query in (base/'queries.sql').read_text().split(';'):
        if query.strip():
            print(query.strip())
            cursor=db.execute(query)
            print(*(c[0] for c in cursor.description),sep=' | ')
            for row in cursor:
                print(*row,sep=' | ')
            print()
