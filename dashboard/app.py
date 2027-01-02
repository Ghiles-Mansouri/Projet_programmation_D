import os

import httpx
import pandas as pd
import streamlit as st

ANALYST_URL = os.getenv("ANALYST_URL", "http://analyst:8001")

st.set_page_config(page_title="Rôtisserie", page_icon="🍗", layout="wide")
st.title("🍗 Rôtisserie : tableau de bord")


@st.cache_data(ttl=10)
def call(path: str, **params) -> dict:
    response = httpx.get(f"{ANALYST_URL}{path}", params=params, timeout=15)
    response.raise_for_status()
    return response.json()


def get(path: str, **params) -> dict:
    """Appelle le service 2 ; affiche un message clair s'il ne répond pas."""
    try:
        return call(path, **params)
    except httpx.HTTPError as exc:
        st.error(f"Le service analyst ne répond pas correctement : {exc}")
        st.stop()


latest_day = get("/stats/daily")
latest_month = get("/stats/monthly")
if not latest_day["day"]:
    st.info("Aucune vente enregistrée pour le moment.")
    st.stop()

tab_day, tab_month = st.tabs(["Par jour", "Par mois"])

with tab_day:
    day = st.date_input("Jour", value=pd.to_datetime(latest_day["day"]).date())
    data = get("/stats/daily", day=day.isoformat())
    col1, col2 = st.columns(2)
    col1.metric("Chiffre d'affaires", f"{data['total_revenue']:.2f} €")
    col2.metric("Articles vendus", data["total_items"])
    if data["by_product"]:
        st.subheader("Articles vendus par produit")
        st.bar_chart(pd.DataFrame(data["by_product"]).set_index("product")["quantity"])
        st.subheader("Chiffre d'affaires par heure")
        st.bar_chart(pd.DataFrame(data["by_hour"]).set_index("hour")["revenue"])
    else:
        st.info("Aucune vente ce jour-là.")

with tab_month:
    month = st.text_input("Mois (AAAA-MM)", value=latest_month["month"])
    data = get("/stats/monthly", month=month)
    best = data["best_day"]
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Chiffre d'affaires", f"{data['total_revenue']:.2f} €")
    col2.metric("Articles vendus", data["total_items"])
    col3.metric("Moyenne par jour", f"{data['avg_daily_revenue']:.2f} €")
    col4.metric("Meilleur jour", best["day"] if best else "-")
    if data["by_day"]:
        st.subheader("Chiffre d'affaires par jour")
        st.line_chart(pd.DataFrame(data["by_day"]).set_index("day")["revenue"])
        st.subheader("Détail par produit")
        st.dataframe(pd.DataFrame(data["by_product"]), use_container_width=True)
    else:
        st.info("Aucune vente ce mois-là.")
