# CACAO — Chocolate Sales Intelligence

A distinct, multi-page Business Intelligence dashboard for the Kaggle Chocolate Sales Dataset (2023–2024). The project uses an editorial cocoa/ivory/copper visual identity and focuses on product, market, channel, and customer decisions rather than copying the reference dashboard's layout.

## Pages
- **Executive Overview:** revenue, profit, transactions, units, margin, monthly trajectory, category mix, markets, channels and automatically generated insights.
- **Product Intelligence:** product and brand rankings, portfolio performance table.
- **Customer & Store Insights:** customer count, average order value, loyalty, store formats, age and gender (where available).
- **Data Quality:** source table profiles, missing values, detected fields and joined dimensions.

## Dataset setup
Download the five CSV files from Kaggle and place them in `data/raw/`:
`sales.csv`, `products.csv`, `stores.csv`, `customers.csv`, `calendar.csv`.

Alternatively, upload all CSV files through the app's sidebar. The sales table is treated as the transaction fact table; product, store, customer and calendar dimensions are joined using their ID fields (calendar can also join on date).

Dataset: https://www.kaggle.com/datasets/ssssws/chocolate-sales-dataset-2023-2024

## Run on Windows
```bash
py -m pip install -r requirements.txt
py -m streamlit run app.py
```

## Notes
- The dashboard does not invent profit. It uses the supplied profit field, or calculates revenue minus cost only if both are available.
- Revenue, quantity and date fields are detected from common column names. The Data Quality page shows detected columns and source table diagnostics.
- If the dataset's actual column names differ from common aliases, the app reports available headers so the mapping can be adjusted precisely.
- The dataset is synthetic, so findings should be presented as practice-dataset insights rather than real market claims.

## Stack
Python · Pandas · NumPy · Streamlit · Plotly
## Business Recommendations

1. Focus on high-revenue chocolate categories to improve product performance.
2. Compare country and store performance to identify markets with growth opportunities.
3. Monitor monthly revenue and profit trends to support better inventory and sales planning.