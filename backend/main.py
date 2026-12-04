# -*- coding: utf-8 -*-
"""국내 수입주류 대시보드 백엔드 (FastAPI).

관세청 품목별 수출입실적 Open API(nitemtrade)를 데이터 소스로 사용한다.
금액은 모두 USD, 중량은 kg으로 반환하며 환율/포맷팅은 프런트 담당.

실행:
    uvicorn main:app --reload --port 8000
"""
from contextlib import asynccontextmanager
from io import BytesIO
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

import customs_api as C
import export_db as E

state: dict = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    state["df"] = C.load_df()
    yield
    state.clear()


app = FastAPI(title="국내 수입주류 대시보드 API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def no_cache(request, call_next):
    """로컬 개발 중 정적 파일이 브라우저에 캐시되어 예전 버전이 보이는 걸 방지."""
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


def df() -> pd.DataFrame:
    return state["df"]


@app.get("/api/health")
def health():
    return {"status": "ok", "rows": int(len(df())), "source": "관세청 품목별 수출입실적 API(nitemtrade)"}


@app.get("/api/raw")
def raw():
    """전체 주류(대구분 불문) 월별 국가×대구분×중구분 원자료.

    프런트 대시보드(전체 주류/연도별 비교)가 클라이언트에서 자체 집계할 수 있도록
    year/month/country/major/minor 단위로 합산한 tidy row를 그대로 반환한다.
    """
    g = (
        df()
        .groupby(["year", "month", "country", "category", "subcategory"])[["value", "volume"]]
        .sum()
        .reset_index()
    )
    g = g[(g["value"] > 0) | (g["volume"] > 0)]
    rows = [
        {
            "year": int(r.year),
            "month": int(r.month),
            "country": r.country,
            "major": r.category,
            "minor": r.subcategory,
            "value": float(r.value),
            "volume": float(r.volume),
        }
        for r in g.itertuples(index=False)
    ]
    return {"rows": rows}


@app.get("/api/export/db.xlsx")
def export_db_xlsx(start: str | None = Query(None, pattern=r"^\d{4}-\d{2}$"),
                   end: str | None = Query(None, pattern=r"^\d{4}-\d{2}$")):
    """DB_RAW(14컬럼 원자료, start~end 기간) + HSCODE_INDEX(전체 코드) 엑셀. 같은 데이터·기간이면 만들어 둔 파일을 재사용한다."""
    full = df()
    lo = int(start.replace("-", "")) if start else int(full["ym"].min())
    hi = int(end.replace("-", "")) if end else int(full["ym"].max())
    if lo > hi:
        raise HTTPException(400, "시작월이 종료월보다 늦습니다")
    d = full[(full["ym"] >= lo) & (full["ym"] <= hi)]
    if d.empty:
        raise HTTPException(400, "해당 기간 데이터가 없습니다")
    key = (lo, hi, len(d), float(d["value"].sum()))
    if state.get("xlsx_key") != key:
        buf = BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as w:
            E.build_export_df(d).to_excel(w, sheet_name="DB_RAW", index=False, startrow=1)
            E.build_index_df(full).to_excel(w, sheet_name="HSCODE_INDEX", index=False)
            w.sheets["DB_RAW"]["A1"] = "[단위: 중량 L (관세청 kg 원값, 1kg=1L 가정), 금액 USD]"
            for name, widths, head in (("DB_RAW", [6, 5, 4, 9, 14, 12, 40, 14, 14, 14, 14, 14, 12, 16], 2),
                                       ("HSCODE_INDEX", [14, 10, 44, 14, 16], 1)):
                ws = w.sheets[name]
                ws.freeze_panes = f"A{head + 1}"
                ws.auto_filter.ref = f"A{head}:{ws.dimensions.split(':')[1]}"
                for i, wd in enumerate(widths):
                    ws.column_dimensions[chr(65 + i)].width = wd
            for row in w.sheets["DB_RAW"].iter_rows(min_row=3, min_col=8, max_col=12):
                for c in row:
                    c.number_format = "#,##0"
        state["xlsx"], state["xlsx_key"] = buf.getvalue(), key
    return Response(
        state["xlsx"],
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="import_data_db_{lo}_{hi}.xlsx"'},
    )


@app.post("/api/reload")
def reload_data():
    """관세청 API에서 전체 데이터를 다시 받아온다(캐시 무시, 수 분 소요)."""
    state["df"] = C.fetch_all(force=True)
    return {"status": "reloaded", "rows": int(len(state["df"]))}


@app.post("/api/refresh")
def refresh():
    """DB를 다시 읽어 메모리 데이터를 교체한다(재시작·API 재수집 없음). 스케줄 갱신 직후 호출용."""
    state["df"] = C.load_df()
    return {"status": "refreshed", "rows": int(len(state["df"]))}


@app.post("/api/reload-recent-month")
def reload_recent_month(yymm: str | None = None):
    """전월(또는 지정 월, 예: 202606)만 다시 받아 병합한다. scheduled_update.py와 동일 로직."""
    state["df"] = C.update_recent_month(target_yymm=yymm)
    return {"status": "reloaded", "rows": int(len(state["df"]))}


# 정적 프런트엔드 (있을 때만 마운트)
static_dir = Path(__file__).resolve().parent / "static"
if static_dir.exists():
    app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="static")
