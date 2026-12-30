# Metric definitions

Every metric has one definition. The web dashboard uses the SQL in `dashboard/metrics.py`, and
Power BI uses the measures with the same names.

| Metric | Definition |
|---|---|
| Net sales | Invoiced amounts without VAT, minus credit notes, converted to EUR with the rate of the invoice month |
| Margin | Net sales minus the cost of the oil, the packaging and the freight |
| Oil cost | Litres shipped × cost per litre of the crop year the oil came from. A lot with oil from two harvests gets the average, weighted by litres |
| Freight | The freight bill of an invoice, split over its lines by litres |
| Orders filled | Units shipped ÷ units ordered |
| Crop year | October to September, so one harvest is never split over two years |
| Hours to press | Hours from picking until pressing starts. For a batch, the average weighted by the weight of the deliveries |
| Oil grade | Extra virgin: acidity up to 0.8% and peroxide up to 20. Virgin: acidity up to 2.0% and peroxide up to 20. Lampante: everything else. The official taste panel is not modelled |
| Extra virgin share | Litres graded extra virgin ÷ litres with a lab result |
| Oil yield | Kilograms of oil ÷ kilograms of olives |
| Demand | Litres customers ordered, also when the stock ran out |

## Why net sales changed

The change against the same months of last year is split into three steps that always add up:

- **Volume:** the change in litres × last year's average price per litre
- **Price:** for every product and channel, litres × the change in price per litre
- **Mix:** the rest, which is the shift towards dearer or cheaper products and channels

## Credit notes

A credit note lowers net sales. It does not lower costs, because returned bottles are written off.
