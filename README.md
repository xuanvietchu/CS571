# Edmonton Housing Sales Dashboard (Python)

Install and run from this folder:

```sh
python3 -m venv .venv

source .venv/bin/activate #mac
.venv\Scripts\activate.bat #windows
```

```sh
python -m pip install -r requirements.txt
uv pip install -r requirements.txt #if using uv

python -m streamlit run app.py
uv run streamlit run app.py
```

This Python implementation uses Pandas for calculations, Plotly for charts and Streamlit for controls.
It keeps the original minimum sample sizes, price bands, map color percentiles, and full-dataset outlier baseline. The scatter sample is now deterministic.
The Streamlit layout follows the original's compact filter panel, KPI cards, and chart grid while keeping Streamlit-native controls and Plotly rendering. Choose a neighbourhood in the filter panel rather than clicking the map or ranking bar; use Plotly's controls to zoom and pan.
