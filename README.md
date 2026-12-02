# Data Quality Pipeline with Quarantine Layer

[![Open in Streamlit](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://big-data-spark-pipeline-fpq9fozykr3m6bkpvq8fhz.streamlit.app)

Personal portfolio project. A Medallion-style pipeline (Bronze → Silver → Gold) on synthetic e-commerce transactions. The generator injects a known share of defects; rule-based checks route every failing row to a Quarantine layer with the name of the rule it failed. A Streamlit dashboard shows the quality report next to the business metrics.

> **Note on the repository name:** despite the name, this implementation uses **Pandas and PyArrow**, not Apache Spark. At this data size a single machine is enough.

## Architecture

```text
[ Seeded generator + injected defects ]
                 │
                 ▼
            [ Bronze ] ──(4 quality rules)──► [ Quarantine ]  (failed rows + failed_rule)
                 │
                 ▼
            [ Silver ]  (rows that passed every rule)
                 │
                 ▼
             [ Gold ] ──► quality_report.json ──► [ Streamlit dashboard ]
```

## Quality rules

| Rule | Quarantines a row when |
|---|---|
| `null_required_field` | `transaction_id`, `category`, `product_price` or `quantity` is null |
| `non_positive_price` | `product_price <= 0` |
| `non_positive_quantity` | `quantity <= 0` |
| `duplicate_transaction_id` | the ID was already seen (first occurrence is kept) |

## Measured run (seed 42)

| | Rows |
|---|---|
| Bronze input | 101,000 (100,000 generated + 1,000 injected duplicates) |
| Passed to Silver | 96,526 |
| Quarantined | 4,474 (4.43%) |
| — null required field | 2,023 |
| — non-positive price | 998 |
| — duplicate ID | 960 |
| — non-positive quantity | 493 |

The full run took under a second in my test environment. The dashboard marks the run red when the quarantine share is above **5%**.

## Design decisions

- **Quarantine instead of delete.** Failing rows are written to their own Parquet file with a `failed_rule` column, so every rejected record can be counted and inspected.
- **Defects are injected on purpose.** A quality gate that never fires cannot be shown to work. The generator breaks a known, seeded share of rows, and the tests check that each defect type is caught.
- **No row is lost.** Silver + Quarantine always equals Bronze; this is a test, not an assumption.
- **Status comes from data.** The dashboard status is computed from the quarantine share against a threshold, not hard-coded.
- **One pipeline module.** Generation, rules and aggregation live in `pipeline.py`; the dashboard and the CLI use the same code.
- **Pandas over Spark.** For ~100k rows a single-process tool is simpler to run and debug; a distributed engine would add setup cost without a benefit here.

## Tests

```bash
pip install pytest
python -m pytest tests
```

7 tests: no row lost, every defect type caught, Silver passes all rules, clean input quarantines nothing, same seed gives the same data, Gold counts match Silver, status turns red above the threshold.

## Project structure

```text
├── pipeline.py            # generation, quality rules, aggregation, report
├── app.py                 # Streamlit dashboard (builds the layers if missing)
├── spark_pipeline.py      # CLI entry point (name kept for compatibility)
├── generate_big_data.py   # CLI entry point (name kept for compatibility)
├── tests/test_pipeline.py
└── requirements.txt
```

## Run locally

```bash
git clone https://github.com/tutarzeliha-ctrl/big-data-spark-pipeline.git
cd big-data-spark-pipeline
pip install -r requirements.txt
python spark_pipeline.py      # writes output_* folders and quality_report.json
streamlit run app.py
```
