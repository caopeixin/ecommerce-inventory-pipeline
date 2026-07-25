from __future__ import annotations

from pathlib import Path
import pandas as pd
from .config import DatabaseSettings


# Fixed allow-list: table names never come from user input.
TABLE_EXPORTS = {
    "mini_orders": "mini_orders.csv",
    "mini_order_items": "mini_order_items.csv",
    "mini_products": "mini_products.csv",
    "mini_variants": "mini_variants.csv",
    "regions": "regions.csv",
}


def extract_allowed_tables(settings: DatabaseSettings, output_dir: Path) -> list[Path]:
    try:
        import pymysql
    except ImportError as exc:
        raise RuntimeError("PyMySQL is required for database extraction. Install project dependencies first.") from exc
    output_dir.mkdir(parents=True, exist_ok=True)
    connection = pymysql.connect(
        host=settings.host,
        port=settings.port,
        user=settings.user,
        password=settings.password,
        database=settings.database,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        read_timeout=30,
        write_timeout=30,
    )
    written: list[Path] = []
    try:
        for table, filename in TABLE_EXPORTS.items():
            frame = pd.read_sql_query(f"SELECT * FROM `{table}`", connection)
            destination = output_dir / filename
            frame.to_csv(destination, index=False, encoding="utf-8-sig")
            written.append(destination)
    finally:
        connection.close()
    return written
