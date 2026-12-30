# Power BI report

The same data and the same definitions as the web dashboard, as a Power BI project (PBIP). The
model is stored as text (TMDL), so every change to a measure shows up in the Git history.

## Open it

1. Install [Power BI Desktop](https://www.microsoft.com/power-platform/products/power-bi/desktop) (Windows, free).
2. Open `Kodra Estate.pbip`.
3. Select **Refresh**. The first refresh loads the data, so the report is empty before it.

The data comes from the `data/marts` folder of this repository. To use your own copy, select
**Transform data > Edit parameters** and set `DataFolder` to the full path, for example
`C:\olive-oil-analytics\data\marts`.

## Check the first refresh

With the year 2026 selected, the report must show these values. They are calculated by the
tested SQL behind the web dashboard.

| Measure | Value |
|---|---|
| Net sales | €1,587,487 |
| Margin % | 49.2% |
| Litres sold | 173,105 |
| Net sales growth | 23.7% |
| Volume effect | €105,724 |
| Mix effect | €173,654 |
| Price effect | €24,758 |

## The model

A star schema: fact tables in the middle, each linked to the shared dimensions.

- **Dimensions:** Date, Customer, Product, Grove
- **Facts:** Sales, Orders, Deliveries, Batches, Stock, Grove sales, Forecast, Outlook
- **Measures:** 34 measures in one table, grouped in folders, each with a description

Technical columns are hidden and automatic sums are switched off, so a report can only use the
defined measures.

Three measures that are easy to get wrong:

- **Net sales last year** compares a running year only up to its last day with data. It stays
  empty if the earlier period is not completely in the data.
- **Stock (l)** takes the last count of a period. Adding stock up over months would be wrong.
- **Price effect** is calculated per product and channel first and then added up, because one
  average price would hide shifts between products.
