# -*- coding: utf-8 -*-
"""MariaDB(customs_raw)에 관세청 원자료를 저장/조회. pickle 캐시와 병행 관리 —
DB가 읽기 소스, pickle은 fallback."""
import os
from pathlib import Path

import pandas as pd
import pymysql
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

COLUMNS = ["year", "month", "ym", "country", "hs", "item", "category", "subcategory",
           "volume", "value", "exp_volume", "exp_value", "balance"]
NUMERIC_COLUMNS = ["volume", "value", "exp_volume", "exp_value", "balance"]


def _clean(df: pd.DataFrame) -> pd.DataFrame:
    """수출/차익 필드가 없던 행은 NaN인데 컬럼이 NOT NULL DEFAULT 0이라 0으로 채운다."""
    df = df.copy()
    df[NUMERIC_COLUMNS] = df[NUMERIC_COLUMNS].fillna(0.0)
    return df


def _conn():
    return pymysql.connect(
        host=os.environ["DB_HOST"],
        port=int(os.environ.get("DB_PORT", 3306)),
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        database=os.environ["DB_NAME"],
        charset="utf8mb4",
    )


def read_df() -> pd.DataFrame:
    conn = _conn()
    try:
        return pd.read_sql(f"SELECT {', '.join(COLUMNS)} FROM customs_raw", conn)
    finally:
        conn.close()


def _insert(cur, rows, batch=2000):
    if not rows:
        return
    sql = f"INSERT INTO customs_raw ({', '.join(COLUMNS)}) VALUES ({', '.join(['%s'] * len(COLUMNS))})"
    for i in range(0, len(rows), batch):
        cur.executemany(sql, rows[i:i + batch])


def replace_all(df: pd.DataFrame):
    """전체 재수집(force reload) 후 테이블 전체를 새 데이터로 교체."""
    df = _clean(df)
    rows = [tuple(r) for r in df[COLUMNS].to_records(index=False)]
    conn = _conn()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM customs_raw")
            _insert(cur, rows)
        conn.commit()
    finally:
        conn.close()


def upsert_months(df: pd.DataFrame, yms: list[int]):
    """지정된 월(ym)만 삭제 후 재삽입 — 매달 갱신용."""
    subset = _clean(df[df["ym"].isin(yms)])
    rows = [tuple(r) for r in subset[COLUMNS].to_records(index=False)]
    conn = _conn()
    try:
        with conn.cursor() as cur:
            if yms:
                placeholders = ",".join(["%s"] * len(yms))
                cur.execute(f"DELETE FROM customs_raw WHERE ym IN ({placeholders})", yms)
            _insert(cur, rows)
        conn.commit()
    finally:
        conn.close()


def row_count() -> int:
    conn = _conn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM customs_raw")
            return cur.fetchone()[0]
    finally:
        conn.close()
