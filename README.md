# Edmonton Housing Sales Dashboard (Python)

Install and run from this folder:

```sh
python3 -m venv .venv

source .venv/bin/activate #mac
.venv\Scripts\activate.bat #windows
```

```sh
python3 -m pip install -r requirements.txt
uv pip install -r requirements.txt #if using uv

python3 -m streamlit run app.py
uv run streamlit run app.py
```

This Python implementation uses Pandas for calculations, Plotly for most charts, and Streamlit for controls.
It keeps the original minimum sample sizes, price bands, map color percentiles, and full-dataset outlier baseline. The Streamlit layout follows the original's compact filter panel, KPI cards, and chart grid.
The map and property-characteristic scatterplot use a locally built interactive component. Use the map's Pan mode to drag around, or Select mode to highlight and click a neighbourhood; scroll to zoom in either mode. Individual sales are loaded only in that map mode. The map and scatterplot display up to 1,200 points per view; zoom and pan to explore different areas.

To rebuild the component after editing its frontend:

```sh
cd interactive_chart/frontend
npm install
npm run build
```
