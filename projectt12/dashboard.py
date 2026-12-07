
import streamlit as st
import pandas as pd

rfm = pd.read_csv("segments.csv")
summary = pd.read_csv("segment_summary.csv")

st.title("Аналитика интернет-магазина")

tab1, tab2 = st.tabs([
    "Главная",
    "Сегментация клиентов"
])

with tab2:
    st.header("Сегментация клиентов")

    selected = st.selectbox(
        "Выберите сегмент",
        ["Все"] + sorted(rfm["segment"].unique().tolist())
    )

    if selected == "Все":
        filtered = rfm
    else:
        filtered = rfm[rfm["segment"] == selected]

    st.metric("Количество клиентов", len(filtered))
    st.dataframe(filtered)
    st.subheader("Показатели сегментов")
    st.dataframe(summary)

    st.image("segments_chart.png")
    st.image("recency_monetary.png")
