# Edmonton Housing Sales Dashboard (Python)

## [Deployed](https://mmeddgguya8oiehxgmxwwy.streamlit.app/)

## User Evaluation

[User Evaluation Document](https://docs.google.com/document/d/1dyBZ4kggyvI62UuOoXWvllfuGGij6T7NS-j4a1hnB34/edit?tab=t.0)

## Set-up

Install and run from this folder:

```sh
python -m venv .venv

source .venv/bin/activate #mac
.venv\Scripts\activate.bat #windows cmd
```

```sh
cd interactive_chart/frontend
npm install
npm run build
cd ../..
```

```sh
python -m pip install -r requirements.txt
uv pip install -r requirements.txt #if using uv

python -m streamlit run app.py
uv run streamlit run app.py
```

Download data as [sales.csv](https://docs.google.com/spreadsheets/d/13XtYcMW8JBv_9_zc9twrmmNZwQU6J5n6V7WuBFa-FNo/edit?gid=1897143376#gid=1897143376)

This Python implementation uses Pandas for calculations, Plotly for most charts, and Streamlit for controls.
It keeps the original minimum sample sizes, price bands, map color percentiles, and full-dataset outlier baseline. The Streamlit layout follows the original's compact filter panel, KPI cards, and chart grid.
The map and property-characteristic scatterplot use a locally built interactive component. Use the map's Pan mode to drag around, or Select mode to highlight and click a neighbourhood; in Individual sales mode, hover or click a sale marker to inspect and pin its full transaction record. On the scatterplot, hover a point for the same sale details and use Select to pin and highlight that transaction on the map. Advanced filters include garage and basement options, plus collapsible filtered-sales and unusual-transaction tables; their open/closed state is preserved when filters are reset. Selecting an unusual-transaction row focuses and highlights just that sale; deselecting the row clears it without reloading the full map point set. The home-details search matches address, house style, exterior, extras, floor, foundation, heat, or material; comma-separated terms match any term and filter the whole dashboard. At full view, scatterplot lot-size ticks use 100-unit increments (for example, 1.1K) and year-built ticks use decade increments; zooming in can reveal finer ticks. Scroll to zoom in either mode. Individual sales are loaded only in that map mode. The map and scatterplot each display up to 1,200 points per view independently; selecting a sale does not increase either chart's point limit. The filtered-sales table shows all matching sales and can be sorted by column.

The six analytics panels below the map can be rearranged by dragging the six-dot handle in each panel's top-right corner. Their order is saved in the browser; the filters and sales map stay fixed.
