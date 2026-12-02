# Data Quality Pipeline with Quarantine Layer

[![Open in Streamlit](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://big-data-spark-pipeline-fpq9fozykr3m6bkpvq8fhz.streamlit.app)

Personal portfolio project. A Medallion-style pipeline (Bronze → Silver → Gold) on synthetic e-commerce transactions, with rule-based quality checks that route failing rows to a Quarantine layer instead of dropping them. Results are served in a Streamlit dashboard.

> **Note on the repository name:** despite the name, this implementation uses **Pandas and PyArrow**, not Apache Spark. The data volume is small enough for a single machine.

## Architecture

```text
[ Synthetic data generator ]
            │
            ▼
      [ Bronze ] ──(quality checks)──► [ Quarantine ]  (failed rows, kept for audit)
            │
            ▼  (cleaning & validation)
      [ Silver ]
            │
            ▼  (aggregations)
       [ Gold ] ──► [ Streamlit dashboard ]
```

## Design decisions

- **Quarantine instead of delete.** Rows that fail a rule are written to their own Parquet output, so every rejected record can be inspected and counted rather than silently lost.
- **Explicit rules at the Silver boundary.** Null checks on critical fields and positive price/quantity rules run before data reaches Silver; Gold is built only from validated rows.
- **Parquet between layers.** Each layer is a columnar file on disk, so any stage can be re-run or inspected on its own.
- **Pandas over Spark.** For this data size a single-process tool is simpler to run and debug; a distributed engine would add setup cost without a benefit here.

## Tech stack

Python · Pandas · PyArrow (Parquet) · Streamlit / Streamlit Community Cloud · Git

## Project structure

```text
├── output_bronze/       # raw generated transactions (Parquet)
├── output_silver/       # validated rows
├── output_gold/         # aggregates by category and country
├── output_quarantine/   # rows that failed quality checks
├── app.py               # pipeline runner + Streamlit dashboard
└── README.md
```

## What the dashboard shows

Revenue, transaction counts and average price by product category and country, with multi-select filters, a table view of each layer and CSV export.

## Run locally

```bash
git clone https://github.com/tutarzeliha-ctrl/big-data-spark-pipeline.git
cd big-data-spark-pipeline
pip install streamlit pandas pyarrow
streamlit run app.py
```
