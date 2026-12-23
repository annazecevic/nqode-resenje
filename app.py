"""A read-only view of the results for the reviewer: streamlit run app.py"""
import csv
from pathlib import Path

import pandas as pd
import streamlit as st

from loader import load_claims, read_document

RESULTS_FILE = Path("results.csv")
LABELS = {
    "MANUAL_REVIEW": "Manual review",
    "REJECTED": "Rejected",
    "APPROVED": "Approved",
}
CELL_COLORS = {
    "Manual review": "background-color: #fdf0d0; color: #8a5a00",
    "Rejected": "background-color: #fbdfdc; color: #a32a1f",
    "Approved": "background-color: #d8f0e2; color: #17663a",
}
BADGE_COLORS = {"MANUAL_REVIEW": "orange", "REJECTED": "red", "APPROVED": "green"}


def load_results():
    with open(RESULTS_FILE, newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def show_table(rows, claims):
    """Shows the claims and returns the one that is clicked, or the first one."""
    data = pd.DataFrame(
        [
            {
                "No.": int(row["id"]),
                "Employee": claims[row["id"]].employee,
                "Description": claims[row["id"]].description,
                "Category": row["category"].capitalize(),
                "Amount": float(row["amount_eur"]),
                "Decision": LABELS[row["decision"]],
            }
            for row in rows
        ]
    )
    table = st.dataframe(
        data.style.map(CELL_COLORS.get, subset=["Decision"]),
        column_config={
            "No.": st.column_config.NumberColumn(width=50),
            "Description": st.column_config.TextColumn(width=250),
            "Amount": st.column_config.NumberColumn("Amount (EUR)", format="%.2f"),
        },
        hide_index=True,
        height=min(600, 37 + 35 * len(rows)),
        on_select="rerun",
        selection_mode="single-row",
    )
    clicked = table.selection.rows
    return rows[clicked[0]] if clicked and clicked[0] < len(rows) else rows[0]


def show_details(row, claim):
    with st.container(border=True):
        st.caption(f"Claim {claim.id} · {claim.employee}")
        st.subheader(claim.description)
        st.badge(LABELS[row["decision"]], color=BADGE_COLORS[row["decision"]])
        st.write(row["reasoning"])
        claimed, on_document = st.columns(2)
        claimed.metric("Claimed", f"{claim.amount_eur:.2f} EUR")
        on_document.metric("On the document", f"{float(row['amount_eur']):.2f} EUR")
        with st.expander(claim.document, expanded=True):
            st.text(read_document(f"data/documents/{claim.document}"))


st.set_page_config(page_title="Expense claims", layout="wide")
st.title("Expense claims")

if not RESULTS_FILE.exists():
    st.warning("There are no results yet. Run python main.py first.")
    st.stop()

all_claims = {claim.id: claim for claim in load_claims("data/claims.csv")}
all_results = load_results()
counts = {
    decision: sum(row["decision"] == decision for row in all_results)
    for decision in LABELS
}

choice = st.radio(
    "Decision",
    ["ALL", *LABELS],
    index=1,
    horizontal=True,
    label_visibility="collapsed",
    format_func=lambda key: (
        f"All ({len(all_results)})" if key == "ALL" else f"{LABELS[key]} ({counts[key]})"
    ),
)
shown = [row for row in all_results if choice in ("ALL", row["decision"])]
if not shown:
    st.info("There are no claims with this decision.")
    st.stop()

list_column, details_column = st.columns([3, 2], gap="large")
with list_column:
    selected = show_table(shown, all_claims)
with details_column:
    show_details(selected, all_claims[selected["id"]])