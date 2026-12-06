from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.db import Database  # noqa: E402


def run() -> None:
    db = Database()
    db.wait_until_ready()

    sql_files = [
        ROOT / "sql" / "01_schema.sql",
        ROOT / "sql" / "02_seed.sql",
    ]
    with db.connect() as conn:
        # autocommit=True evita conflito de transação aninhada quando o script SQL
        # contém BEGIN;/COMMIT; explícitos (como 02_seed.sql) no psycopg3.
        conn.autocommit = True
        for sql_file in sql_files:
            print(f"Executando {sql_file.name}...")
            sql_content = sql_file.read_text(encoding="utf-8")
            with conn.cursor() as cur:
                cur.execute(sql_content)
    print("Banco de dados LPI inicializado com sucesso (esquema + dados de teste).")


if __name__ == "__main__":
    run()
