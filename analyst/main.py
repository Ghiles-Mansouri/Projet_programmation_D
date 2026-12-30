"""Service 2 - Analyst : récupère les ventes du collector et calcule des statistiques."""
import os
from typing import Optional

import httpx
import pandas as pd
from fastapi import FastAPI, HTTPException, Query

app = FastAPI(title="Analyst", root_path=os.getenv("ROOT_PATH", ""))

COLLECTOR_URL = os.getenv("COLLECTOR_URL", "http://collector:8000")


# ---------- Communication avec le service 1 (REST) ----------
def fetch_transactions() -> list:
    """Demande toutes les ventes au collector. Seul point de contact avec le service 1."""
    try:
        response = httpx.get(f"{COLLECTOR_URL}/transactions", timeout=10)
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Collector unreachable: {exc}")
    return response.json()


# ---------- Nettoyage et calculs (Pandas) ----------
def load_dataframe() -> pd.DataFrame:
    df = pd.DataFrame(fetch_transactions())
    if df.empty:
        return df
    # nettoyage : doublons et lignes incomplètes
    df = df.drop_duplicates(subset="id").dropna()
    if df.empty:
        return df
    # ISO8601 + utc : accepte les dates avec ou sans microsecondes et fuseau horaire
    df["sold_at"] = pd.to_datetime(
        df["sold_at"], format="ISO8601", utc=True
    ).dt.tz_localize(None)
    df["revenue"] = df["quantity"] * df["unit_price"]
    return df


def summarize(frame: pd.DataFrame, key: str) -> list:
    out = (
        frame.groupby(key)
        .agg(quantity=("quantity", "sum"), revenue=("revenue", "sum"))
        .reset_index()
    )
    out["revenue"] = out["revenue"].round(2)
    return out.to_dict(orient="records")


# ---------- API ----------
@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/stats/daily")
def stats_daily(day: Optional[str] = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$")):
    """day = AAAA-MM-JJ. Par défaut : le dernier jour qui a des ventes."""
    df = load_dataframe()
    if df.empty:
        return {"day": day, "total_revenue": 0.0, "total_items": 0,
                "by_product": [], "by_hour": []}
    df["day"] = df["sold_at"].dt.strftime("%Y-%m-%d")
    day = day or df["day"].max()
    d = df[df["day"] == day].copy()
    d["hour"] = d["sold_at"].dt.hour
    return {
        "day": day,
        "total_revenue": round(float(d["revenue"].sum()), 2),
        "total_items": int(d["quantity"].sum()),
        "by_product": summarize(d, "product"),
        "by_hour": summarize(d, "hour"),
    }


@app.get("/stats/monthly")
def stats_monthly(month: Optional[str] = Query(None, pattern=r"^\d{4}-\d{2}$")):
    """month = AAAA-MM. Par défaut : le dernier mois qui a des ventes."""
    df = load_dataframe()
    if df.empty:
        return {"month": month, "total_revenue": 0.0, "total_items": 0,
                "avg_daily_revenue": 0.0, "best_day": None,
                "by_day": [], "by_product": []}
    df["month"] = df["sold_at"].dt.strftime("%Y-%m")
    month = month or df["month"].max()
    m = df[df["month"] == month].copy()
    m["day"] = m["sold_at"].dt.strftime("%Y-%m-%d")
    by_day = summarize(m, "day")
    best_day = None
    if by_day:
        best = max(by_day, key=lambda r: r["revenue"])
        best_day = {"day": best["day"], "revenue": best["revenue"]}
    total = float(m["revenue"].sum())
    return {
        "month": month,
        "total_revenue": round(total, 2),
        "total_items": int(m["quantity"].sum()),
        "avg_daily_revenue": round(total / len(by_day), 2) if by_day else 0.0,
        "best_day": best_day,
        "by_day": by_day,
        "by_product": summarize(m, "product"),
    }
