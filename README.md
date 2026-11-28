# Edmonton Housing Sales Dashboard (Python)

Install and run from this folder:

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

This Python implementation uses Pandas for calculations, Plotly for charts and Streamlit for controls.
It keeps the original minimum sample sizes, price bands, map color percentiles, and full-dataset outlier baseline. The scatter sample is now deterministic.
The neighbourhood selector replaces clicking a map or ranking bar to filter; Plotly provides its own zoom/pan/reset controls. The layout and rendering differ from the original HTML.
