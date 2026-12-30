# Olive oil analytics

[![tests](https://github.com/erdi121/olive-oil-analytics/actions/workflows/tests.yml/badge.svg)](https://github.com/erdi121/olive-oil-analytics/actions/workflows/tests.yml)

A data warehouse and two dashboards for an olive oil producer: from messy exports of three
systems to clear answers about quality, margin and stock.

Built with Python, SQL, dbt, DuckDB, Streamlit and Power BI.

**[Open the live dashboard](https://kodra-estate.streamlit.app)**. If it is asleep, wake it with the
button on the page and wait a moment.

[![Overview page: net sales rose 24% and the margin grew from 33% to 49%](docs/images/overview.png)](https://kodra-estate.streamlit.app)

Kodra Estate is an invented company and all data is simulated.

## What the data says

- **The oil will run out.** With the expected demand, the cellar is empty around 3 September
  2027, before the next harvest. About 17,100 litres will be missing by the end of that month.
- **Waiting costs quality.** Olives pressed within a day always gave extra virgin oil. After two
  days, only 5% of the batches did. Since trucks book a delivery slot, the share of extra virgin
  oil rose from 79% to 98%.
- **Small far orders lose money.** 95 of 110 export orders under €500 to four far markets cost
  more than they brought in, because freight has a minimum charge.

![Stock outlook: extra virgin oil runs out around 3 September 2027](docs/images/stock-outlook.png)

## How it works

```mermaid
flowchart TB
    A["Production app<br>CSV files"] --> W
    B["Accounting<br>monthly exports"] --> W
    C["Spreadsheets<br>customers, prices"] --> W
    subgraph W["Warehouse, built with dbt in DuckDB"]
        direction LR
        R["raw<br>unchanged"] --> S["staging<br>cleaned"] --> I["intermediate<br>joined, costed"] --> M["marts<br>star schema"]
    end
    W --> F["Demand forecast"]
    W --> D["Web dashboard"]
    W --> P["Power BI report"]
    W ~~~ X[" "]
    style X fill:none,stroke:none
```

The production files have the same tables as the export of
[olive-trace](https://github.com/erdi121/olive-trace), the traceability app of the same company.

### The star schema

Six fact tables share four dimensions, so a filter on a customer or a year works everywhere it makes
sense.

| Fact table | One row per | Date | Customer | Product | Grove |
|---|---|:---:|:---:|:---:|:---:|
| `fct_sales` | invoice line | ✓ | ✓ | ✓ | |
| `fct_orders` | invoice | ✓ | ✓ | | |
| `fct_deliveries` | truck of olives | ✓ | | | ✓ |
| `fct_batches` | pressing batch | ✓ | | | |
| `fct_grove_sales` | grove and month | ✓ | | | ✓ |
| `fct_stock_month_end` | tank or product at month end | ✓ | | | |

## Run it

You need Python 3.11 or newer. The dashboard starts right away, because the finished tables are
part of the repository.

```
git clone https://github.com/erdi121/olive-oil-analytics.git
cd olive-oil-analytics
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
streamlit run dashboard/app.py
```

On macOS and Linux, activate with `source .venv/bin/activate`.

| Command | What it does |
|---|---|
| `python -m olive_analytics build` | Loads the source files, builds and tests the warehouse, makes the forecast and exports the tables |
| `python -m olive_analytics simulate` | Creates the source files again |
| `pytest` | Runs all tests |

The Power BI report is in [`powerbi`](powerbi/README.md).

## Decisions worth explaining

**Raw data stays raw.** The loader changes nothing. Every correction is a line of SQL that can be
read and tested, and the dashboard shows how many rows each rule touched.

**The export layout changed in the middle.** Until June 2025 the accounting program wrote Albanian
headers, decimal commas and dates like 28.02.2024. After an upgrade it wrote English headers and
decimal points. Two small models bring both to one form, and a unit test proves that the same sale
looks the same in both.

**Old sales keep their old discount tier.** Customers move between discount tiers. The customer
table keeps every period (slowly changing dimension type 2), so last year's figures do not change
when a customer moves up.

**Demand is what customers ordered, not what was shipped.** The cellar ran low in autumn 2025. A
forecast based on shipments would learn that customers wanted less.

**A biased forecast is worse than an inaccurate one.** Random misses cancel out over ten months. A
forecast that is always too low empties the cellar. The model is chosen by error and bias together.

**Simulated data can prove the analysis right.** The simulation contains [known effects](docs/planted_effects.md)
and a counted number of mistakes. The tests check that the pipeline finds them.

## Tests

- 61 checks inside the warehouse: keys, relationships, allowed values, and balances such as "oil
  pressed = oil bottled + oil lost + oil in the tanks"
- 73 Python tests: the warehouse against the simulated truth, the metrics, every dashboard page,
  and the Power BI model against the tables it reads

They run on every push. If a check fails, the dashboard data is not replaced.

## Folders

| Folder | Content |
|---|---|
| `data/raw` | Source files, as the systems export them |
| `data/marts` | Finished tables for the dashboards |
| `dbt` | SQL models and data tests |
| `src/olive_analytics` | Loader, forecast, pipeline and the simulation |
| `dashboard` | Web dashboard. All metrics are in `metrics.py` |
| `powerbi` | Power BI project |
| `docs` | [Metric definitions](docs/metrics.md) and [planted effects](docs/planted_effects.md) |
