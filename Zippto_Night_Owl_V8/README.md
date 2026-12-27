# Zippto Night Owl Analytics

An end-to-end business analytics project evaluating the profitability of midnight-to-4 AM grocery delivery across four cities and the impact of waiving delivery fees.

**Recommendation: Pause expansion and retest delivery pricing.** Free delivery increased order frequency during the pilot while reducing variable contribution per assigned user.

| Metric | Result |
| --- | ---: |
| Night deliveries during the launch period | 29,343 |
| Total night contribution | −₹631,513 |
| Night orders per assignee, free delivery vs. control | +14.85% |
| Variable contribution per assignee, free delivery vs. control | −₹12.48 |

*Launch period: 28 September–22 November 2026. Night orders were placed from midnight to 4 AM IST.*

## Dashboard

![Zippto Night Owl executive dashboard](docs/previews/Night_Owl_Overview.png)

- **Operations and unit economics** — Explore order volume, revenue, costs, and contribution by city, store, hour, and experiment group.
- **Experiment and retention** — Compare free delivery with the control group, track weekly effects, and analyze repeat purchasing.
- **Demand forecasting** — Compare forecast models and review city-level demand against break-even volume.
- **Decision lab** — Model how delivery fees, rider costs, and nightly order volume affect break-even. [Simulator preview](docs/previews/Decision_lab.png)
- **Store explorer** — Compare observed demand and contribution across stores and hours. [Explorer preview](docs/previews/Store_explorer.png)

## Analysis and deliverables

The pipeline uses **Python, DuckDB SQL, and Pandas** to clean and validate the data, reconcile refunds and operating costs, and verify the published results. The interactive dashboard is built with **Streamlit**.

| Deliverable | Contents |
| --- | --- |
| [CFO memo](reports/CFO_Memo.pdf) | Executive recommendation and decision rationale |
| [Final report](reports/Final_Report.pdf) | Findings, methods, and limitations |
| [Results workbook](outputs/answers.xlsx) | Analysis outputs and supporting SQL |
| [Validation audit](V8_AUDIT_REPORT.md) | Data quality and reproducibility checks |
| [Deployment guide](DEPLOYMENT.md) | Local and hosted deployment instructions |

## Run locally on Windows

With Python 3.12 on PATH, open PowerShell in the `Zippto_Night_Owl_V8` folder and run:

```powershell
.\Setup.bat
.\Start-Offline.bat
```

Open [localhost:8501](http://localhost:8501). Offline mode uses packaged aggregates and supports city, day/night, week, and experiment filters.

For full detail and a reproducible rebuild, use the [official v1.1 dataset archive](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip):

```powershell
$env:ZIP_PTO_DATA = "C:\data\zippto_night_owl_v1.1.zip"
.\.venv\Scripts\python.exe run.py
.\Test.bat
.\Start.bat
```
