"""Interactive Edmonton housing dashboard. Run: streamlit run app.py."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
import streamlit.components.v1 as components

ROOT = Path(__file__).resolve().parent
SCORES = ['walk_score', 'transit_score', 'bike_score']
DISPLAY_POINT_LIMIT = 1200
SEARCH_COLUMNS = (
    'address',
    'neighbourhood',
    'property_class',
    'house_style',
    'L_exteriorConstruction1',
    'L_extras',
    'L_flooringType',
    'L_foundationType',
    'L_heating',
    'L_roofMaterial',
)
LABELS = {c: c.replace('_', ' ').title() for c in [*SCORES, 'living_area',
          'lot_size', 'year_built', 'bedrooms', 'bathrooms', 'price', 'property_class']}
COLORS = ['#2f6fed', '#e8873a', '#2e9d6a']
SCALE = [[0, '#3b6fe0'], [1/3, '#3fc1a5'], [2/3, '#f2d14b'], [1, '#e5533d']]
INTERACTIVE_CHART = components.declare_component(
    'interactive_chart', path=str(ROOT / 'interactive_chart' / 'frontend' / 'dist')
)

DASHBOARD_CSS = """
<style>
[data-testid="stHeader"] {
    background: transparent;
}
.block-container {
    max-width: 1440px;
    padding: 2rem 1.5rem 4rem;
}
h1 {
    font-size: clamp(1.8rem, 3vw, 2.4rem);
    letter-spacing: -0.035em;
    margin-bottom: 0.15rem;
}
h2, h3 {
    letter-spacing: -0.02em;
}
[data-testid="stMetric"] {
    height: 100%;
    padding: 0.9rem 1rem;
    border: 1px solid color-mix(in srgb, currentColor 14%, transparent);
    border-radius: 12px;
    background: color-mix(in srgb, currentColor 3%, transparent);
}
[data-testid="stMetricValue"] {
    font-size: clamp(1.1rem, 2vw, 1.6rem);
}
[data-testid="stVerticalBlockBorderWrapper"] {
    border-radius: 12px;
}
[data-testid="stPlotlyChart"] {
    border-radius: 8px;
}
[data-testid="stDataFrame"] {
    border: 1px solid color-mix(in srgb, currentColor 14%, transparent);
    border-radius: 10px;
    overflow: hidden;
}
@media (max-width: 700px) {
    .block-container {
        padding: 1.25rem 0.75rem 2rem;
    }
}
.dashboard-reorder-grid {
    display: grid !important;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 1rem !important;
}
.dashboard-reorder-panel {
    min-width: 0;
}
.dashboard-panel-heading {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
    margin-bottom: 0.5rem;
}
.dashboard-panel-heading h3 {
    margin: 0;
    font-size: 1.2rem;
    letter-spacing: -0.02em;
}
.dashboard-panel-drag-handle {
    display: grid;
    flex: 0 0 auto;
    place-items: center;
    width: 2rem;
    height: 2rem;
    padding: 0;
    border: 1px solid color-mix(in srgb, currentColor 16%, transparent);
    border-radius: 0.5rem;
    background: color-mix(in srgb, currentColor 4%, transparent);
    color: inherit;
    cursor: grab;
    touch-action: none;
    user-select: none;
    -webkit-user-drag: none;
}
.dashboard-panel-drag-handle:hover {
    background: color-mix(in srgb, currentColor 9%, transparent);
}
.dashboard-panel-drag-handle:active,
.dashboard-panel-drag-handle.dashboard-panel-dragging {
    cursor: grabbing;
}
.dashboard-panel-drag-handle svg {
    width: 1rem;
    height: 1rem;
    fill: currentColor;
    opacity: 0.72;
}
.dashboard-reorder-panel.dashboard-drop-target {
    outline: 2px solid #2f6fed;
    outline-offset: 2px;
}
@media (max-width: 700px) {
    .dashboard-reorder-grid {
        grid-template-columns: minmax(0, 1fr);
    }
}
</style>
"""


PANEL_REORDER_SCRIPT = """
<script>
(() => {
  const panels = [
    ["monthly", "panel_monthly"],
    ["ranking", "panel_ranking"],
    ["distribution", "panel_distribution"],
    ["classes", "panel_classes"],
    ["scatter", "panel_scatter"],
    ["accessibility", "panel_accessibility"],
  ];
  const storageKey = "edmonton-sales-dashboard-panel-order-v1";
  const state = window.__edmontonPanelReorder || (window.__edmontonPanelReorder = {
    order: panels.map(([id]) => id),
    draggedId: null,
    dropTarget: null,
    pointerDrag: null,
    initialized: false,
  });
  const validOrder = (order) =>
    Array.isArray(order)
    && order.length === panels.length
    && new Set(order).size === panels.length
    && panels.every(([id]) => order.includes(id));

  if (!state.initialized) {
    try {
      const saved = JSON.parse(window.localStorage.getItem(storageKey) || "null");
      if (validOrder(saved)) state.order = saved;
    } catch (error) {
      console.warn("Could not load saved dashboard panel order.", error);
    }

    document.addEventListener("pointerdown", (event) => {
      const handle = event.target.closest(".dashboard-panel-drag-handle");
      if (!handle || event.button !== 0) return;
      state.pointerDrag = {
        id: handle.dataset.panelId,
        pointerId: event.pointerId,
        startX: event.clientX,
        startY: event.clientY,
        active: false,
        handle,
      };
    });

    document.addEventListener("pointermove", (event) => {
      const drag = state.pointerDrag;
      if (!drag || drag.pointerId !== event.pointerId) return;
      if (!drag.active) {
        if (Math.hypot(event.clientX - drag.startX, event.clientY - drag.startY) < 6) return;
        drag.active = true;
        state.draggedId = drag.id;
        drag.handle.classList.add("dashboard-panel-dragging");
      }
      event.preventDefault();
      const target = document.elementFromPoint(event.clientX, event.clientY)
        ?.closest(".dashboard-reorder-panel");
      updateDropTarget(target && target.dataset.reorderPanelId !== drag.id ? target : null);
    });

    document.addEventListener("pointerup", (event) => {
      const drag = state.pointerDrag;
      if (!drag || drag.pointerId !== event.pointerId) return;
      if (drag.active) {
        const target = document.elementFromPoint(event.clientX, event.clientY)
          ?.closest(".dashboard-reorder-panel");
        if (target && target.dataset.reorderPanelId !== drag.id) {
          reorderPanel(drag.id, target, event.clientX, event.clientY);
        }
      }
      clearDragState();
    });

    document.addEventListener("pointercancel", clearDragState);
    state.initialized = true;
  }

  function updateDropTarget(target) {
    if (state.dropTarget === target) return;
    if (state.dropTarget) state.dropTarget.classList.remove("dashboard-drop-target");
    state.dropTarget = target;
    if (target) target.classList.add("dashboard-drop-target");
  }

  function reorderPanel(draggedId, target, x, y) {
    const rect = target.getBoundingClientRect();
    const after = y > rect.top + rect.height / 2
      || (y >= rect.top && y <= rect.bottom && x > rect.left + rect.width / 2);
    const nextOrder = [...state.order];
    nextOrder.splice(nextOrder.indexOf(draggedId), 1);
    const targetIndex = nextOrder.indexOf(target.dataset.reorderPanelId);
    nextOrder.splice(targetIndex + (after ? 1 : 0), 0, draggedId);
    state.order = nextOrder;
    try {
      window.localStorage.setItem(storageKey, JSON.stringify(state.order));
    } catch (error) {
      console.warn("Could not save dashboard panel order.", error);
    }
    applyOrder();
  }

  function clearDragState() {
    updateDropTarget(null);
    if (state.pointerDrag) {
      state.pointerDrag.handle.classList.remove("dashboard-panel-dragging");
    }
    state.draggedId = null;
    state.pointerDrag = null;
  }

  function applyOrder() {
    const nodes = panels.map(([id, key]) => ({
      id,
      node: document.querySelector(`.st-key-${key}`),
    }));
    if (nodes.some(({ node }) => !node)) return false;
    const items = nodes.map(({ id, node }) => ({ id, item: node.parentElement }));
    const grid = items[0].item.parentElement;
    if (items.some(({ item }) => item.parentElement !== grid)) {
      console.warn("Dashboard panels do not share a layout container.");
      return false;
    }
    grid.classList.add("dashboard-reorder-grid");
    for (const { id, item } of items) {
      item.classList.add("dashboard-reorder-panel");
      item.dataset.reorderPanelId = id;
      item.style.order = String(state.order.indexOf(id));
    }
    return true;
  }

  applyOrder();
  if (!state.observer) {
    state.observer = new MutationObserver(() => applyOrder());
    state.observer.observe(document.body, { childList: true, subtree: true });
  }
})();
</script>
"""


def panel_heading(title, panel_id):
    st.markdown(
        f"""
        <div class="dashboard-panel-heading">
            <h3>{title}</h3>
            <button class="dashboard-panel-drag-handle" type="button"
                    data-panel-id="{panel_id}"
                    aria-label="Drag to rearrange {title}"
                    title="Drag to rearrange">
                <svg viewBox="0 0 16 16" aria-hidden="true">
                    <circle cx="4" cy="4" r="1.25"></circle>
                    <circle cx="12" cy="4" r="1.25"></circle>
                    <circle cx="4" cy="8" r="1.25"></circle>
                    <circle cx="12" cy="8" r="1.25"></circle>
                    <circle cx="4" cy="12" r="1.25"></circle>
                    <circle cx="12" cy="12" r="1.25"></circle>
                </svg>
            </button>
        </div>
        """,
        unsafe_allow_html=True,
    )

@st.cache_data
def load_data():
    sales = pd.read_csv(ROOT / 'sales.csv')
    close_dates = pd.to_datetime(sales['closeDate'], errors='coerce', utc=True)
    sales = sales.rename(columns={
        'assessmentClass': 'property_class',
        'bathroomsCount': 'bathrooms',
        'bedroomsCount': 'bedrooms',
        'livingArea': 'living_area',
        'lotSizeArea': 'lot_size',
        'yearBuilt': 'year_built',
        'neighbourhoodName': 'neighbourhood',
        'lat': 'latitude',
        'lon': 'longitude',
        'walkscore': 'walk_score',
        'transitscore': 'transit_score',
        'bikescore': 'bike_score',
        'houseStyle': 'house_style',
    })
    in_period = close_dates.ge(pd.Timestamp('2025-12-01', tz='UTC')) & close_dates.lt(
        pd.Timestamp('2026-10-01', tz='UTC')
    )
    sales = sales.loc[in_period & sales.price.notna()].copy()
    sales['month'] = close_dates.loc[sales.index].dt.strftime('%Y-%m')
    sales['close_date'] = close_dates.loc[sales.index]
    geo = json.loads((ROOT / 'neighbourhoods.geojson').read_text())
    typical = summary(sales, ['neighbourhood', 'property_class'], 10)
    sales = sales.join(typical['median'].rename('typical_price'),
                       on=['neighbourhood', 'property_class'])
    return sales, geo


def summary(data, group, minimum=1):
    stats = data.groupby(group)['price'].agg(sales='count', median='median')
    return stats[stats.sales >= minimum]


def quantile(values, p):
    """Match the original dashboard's non-interpolated percentile."""
    values = np.sort(np.asarray(values.dropna()))
    return values[min(len(values)-1, int(p * len(values)))] if len(values) else np.nan


def money(value):
    return f'${value:,.0f}' if pd.notna(value) else 'n/a'


def filter_searchable_sales(data, search_term):
    terms = [term.strip() for term in search_term.split(',') if term.strip()]
    if not terms:
        return data
    searchable = data.loc[:, SEARCH_COLUMNS].astype('string')
    matches = pd.Series(True, index=data.index)
    for term in terms:
        matches &= searchable.apply(
            lambda column: column.str.contains(
                term, case=False, regex=False, na=False
            )
        ).any(axis=1)
    return data.loc[matches]


def reset_filter_state():
    defaults = {
        'cls': 'All',
        'bed': 'All',
        'bath': 'All',
        'minimum': 0,
        'maximum': 0,
        'nb': 'All',
        'garage': 'All',
        'basement': 'All',
        'transaction_search': '',
    }
    defaults.update({score: 0 for score in SCORES})
    for key, value in defaults.items():
        st.session_state[key] = value


def clear_pinned_sale():
    st.session_state['pinned_sale'] = None


def serializable_sale_value(value):
    if pd.isna(value):
        return None
    if isinstance(value, pd.Timestamp):
        return value.strftime('%Y-%m-%d')
    if isinstance(value, np.generic):
        return value.item()
    return value


def sale_details_record(sale_id, row):
    return {
        'id': int(sale_id),
        'latitude': float(row.latitude),
        'longitude': float(row.longitude),
        'close_date': serializable_sale_value(row.close_date),
        'address': str(row.address),
        'neighbourhood': str(row.neighbourhood),
        'price': float(row.price),
        'property_class': serializable_sale_value(row.property_class),
        'bedrooms': serializable_sale_value(row.bedrooms),
        'bathrooms': serializable_sale_value(row.bathrooms),
        'living_area': serializable_sale_value(row.living_area),
        'lot_size': serializable_sale_value(row.lot_size),
        'year_built': serializable_sale_value(row.year_built),
    }


def filters(data):
    with st.container(border=True):
        heading, reset = st.columns([5, 1])
        with heading:
            st.markdown('#### Refine sales')
        with reset:
            st.button('Reset filters', on_click=reset_filter_state)

        cls_col, bed_col, bath_col, min_col, max_col, nb_col = st.columns(
            [1.35, 0.8, 0.8, 1, 1, 1.5]
        )
        cls = cls_col.selectbox(
            'Property class', ['All', *sorted(data.property_class.unique())], key='cls'
        )
        bed = bed_col.selectbox('Bedrooms', ['All', '1', '2', '3', '4', '5+'], key='bed')
        bath = bath_col.selectbox('Bathrooms', ['All', '1', '2', '3', '4+'], key='bath')
        minimum = min_col.number_input('Min price', min_value=0, step=10000, value=0, key='minimum')
        maximum = max_col.number_input(
            'Max price (0 = any)', min_value=0, step=10000, value=0, key='maximum'
        )
        nb = nb_col.selectbox(
            'Neighbourhood', ['All', *sorted(data.neighbourhood.dropna().unique())], key='nb'
        )

    with st.expander(
        'Advanced filters and transaction details',
        key='advanced_filters_open',
        on_change='rerun',
    ):
        score_cols = st.columns(3)
        limits = {
            score: column.slider(
                'Minimum ' + LABELS[score], 0, 100, 0, key=score
            )
            for score, column in zip(SCORES, score_cols)
        }

        garage_col, basement_col = st.columns(2)
        garage = garage_col.selectbox(
            'Garage', ['All', 'Yes', 'No', 'Not recorded'], key='garage'
        )
        basement_values = (
            data['basement'].astype('string').str.strip().str.replace('_', ' ', regex=False)
        )
        basement_options = sorted(
            {value.title() for value in basement_values.dropna().unique()}
        )
        basement = basement_col.selectbox(
            'Basement',
            ['All', *basement_options, 'Not recorded'],
            key='basement',
        )
        search_term = st.text_input(
            'Search address, neighbourhood, property class, or home details',
            key='transaction_search',
            placeholder='Address, neighbourhood, property class, House Style, Exterior, Extra utilities, foundation, heat, material: separate with commas',
            help='Separate searches with commas; a sale must match every term in at least one searchable field. Terms can match different fields. Filters the entire dashboard.',
        )

        mask = data.price.ge(minimum)
        if maximum:
            mask &= data.price.le(maximum)
        if cls != 'All':
            mask &= data.property_class.eq(cls)
        for col, value in [('bedrooms', bed), ('bathrooms', bath)]:
            if value != 'All':
                n = int(value.rstrip('+'))
                mask &= data[col].ge(n) if value.endswith('+') else np.floor(data[col]).eq(n) if col == 'bathrooms' else data[col].eq(n)
        for col, value in limits.items():
            if value:
                mask &= data[col].ge(value)
        if garage == 'Yes':
            mask &= data['garage'].eq(1)
        elif garage == 'No':
            mask &= data['garage'].eq(0)
        elif garage == 'Not recorded':
            mask &= data['garage'].isna()
        if basement == 'Not recorded':
            mask &= basement_values.isna()
        elif basement != 'All':
            mask &= basement_values.str.casefold().eq(basement.casefold()).fillna(False)
        base = filter_searchable_sales(data[mask], search_term)
        filtered = base if nb == 'All' else base[base.neighbourhood.eq(nb)]

        pinned_sale = st.session_state.get('pinned_sale')
        if pinned_sale:
            with st.expander(
                'Selected map sale details',
                key='selected_map_sale_details_open',
                on_change='rerun',
            ):
                sale_id = pinned_sale.get('id')
                if sale_id not in data.index:
                    st.error('The selected sale is no longer available.')
                else:
                    selected_sale = data.loc[[sale_id]].copy()
                    selected_sale['price_ratio'] = (
                        selected_sale['price'] / selected_sale['typical_price']
                    )
                    st.dataframe(
                        selected_sale,
                        hide_index=True,
                        key='selected_map_sale_details_table',
                        column_config={
                            'close_date': st.column_config.DateColumn('Close date'),
                            'price': st.column_config.NumberColumn(
                                'Sale price', format='dollar'
                            ),
                            'typical_price': st.column_config.NumberColumn(
                                'Typical price', format='dollar'
                            ),
                            'price_ratio': st.column_config.NumberColumn(
                                'Price vs typical', format='%.2fx'
                            ),
                        },
                    )
                st.button('Clear selected sale', on_click=clear_pinned_sale)

        with st.expander(
            'Filtered transactions',
            key='filtered_transactions_open',
            on_change='rerun',
        ):
            st.caption(
                f'{len(filtered):,} transactions match the current filters. '
                'The map may sample up to 1,200 points per view; this table includes all matching transactions.'
            )
            transaction_columns = [
                'close_date', 'address', 'neighbourhood', 'property_class', 'price',
                'bedrooms', 'bathrooms', 'living_area', 'lot_size', 'year_built',
                'garage', 'house_style', 'basement', 'L_exteriorConstruction1',
                'L_extras', 'L_flooringType', 'L_foundationType', 'L_heating',
                'L_roofMaterial',
            ]
            transaction_labels = {
                'close_date': 'Close date',
                'address': 'Address',
                'neighbourhood': 'Neighbourhood',
                'property_class': 'Property class',
                'price': 'Sale price',
                'bedrooms': 'Bedrooms',
                'bathrooms': 'Bathrooms',
                'living_area': 'Living area (sq ft)',
                'lot_size': 'Lot size',
                'year_built': 'Year built',
                'house_style': 'House style',
                'L_exteriorConstruction1': 'Exterior',
                'L_extras': 'Extras',
                'L_flooringType': 'Floor',
                'L_foundationType': 'Foundation',
                'L_heating': 'Heat',
                'L_roofMaterial': 'Material',
            }
            available_columns = [column for column in transaction_columns if column in filtered]
            transactions = filtered.loc[:, available_columns].rename(columns=transaction_labels)
            st.caption(
                f'Showing {len(transactions):,} matching transactions. Click a column heading to sort.'
            )
            st.dataframe(
                transactions,
                hide_index=True,
                column_config={
                    'Close date': st.column_config.DateColumn('Close date'),
                    'Sale price': st.column_config.NumberColumn('Sale price', format='dollar'),
                    'Living area (sq ft)': st.column_config.NumberColumn(format='localized'),
                    'Lot size': st.column_config.NumberColumn(format='localized'),
                },
                key='filtered_transactions',
            )

        with st.expander(
            'Unusual transactions',
            key='unusual_transactions_open',
            on_change='rerun',
        ):
            st.caption(
                'Compared with the full dataset median for the same neighbourhood and class '
                '(at least 10 sales). Select a row to focus and highlight it on the map; '
                'deselect the row or click the highlighted marker again to clear it.'
            )
            unusual_rows = outliers(filtered)
            st.session_state['_unusual_transaction_ids'] = [
                int(sale_id) for sale_id in unusual_rows.index
            ]
            st.dataframe(
                unusual_rows,
                hide_index=True,
                key='unusual_transactions',
                on_select='rerun',
                selection_mode='single-row',
                column_config={
                    'price': st.column_config.NumberColumn('Sale price', format='dollar'),
                    'typical_price': st.column_config.NumberColumn('Typical price', format='dollar'),
                    'price_ratio': st.column_config.NumberColumn('Price vs typical', format='%.2fx'),
                },
            )
    return base, filtered, nb


def kpis(data):
    valid = data[data.living_area.ne(0) & data.living_area.notna()]
    area = valid.living_area.median()
    year = data.year_built.replace(0, np.nan).median()
    values = [('Sales', f'{len(data):,}'), ('Median price', money(data.price.median())),
              ('Typical range (5–95%)', f'${quantile(data.price,.05)/1000:.0f}K – ${quantile(data.price,.95)/1000:.0f}K'),
              ('Median $ per sq ft', money((valid.price / valid.living_area).median())),
              ('Median living area', f'{area:,.0f} sq ft' if pd.notna(area) else 'n/a'),
              ('Median year built', f'{year:.0f}' if pd.notna(year) else 'n/a')]
    columns = st.columns(6)
    for column, (label, value) in zip(columns, values):
        column.metric(label, value)


@st.cache_data
def geo_bounds(geo):
    coordinates = [
        point
        for feature in geo['features']
        for ring in feature['geometry']['coordinates']
        for point in ring
    ]
    return {
        'west': min(point[0] for point in coordinates),
        'east': max(point[0] for point in coordinates),
        'south': min(point[1] for point in coordinates),
        'north': max(point[1] for point in coordinates),
    }


def map_plot_data(data, geo, mode, selected, view):
    stats = summary(data, 'neighbourhood', 3)
    stats_by_neighbourhood = stats.to_dict(orient='index')
    features = []
    for feature in geo['features']:
        name = feature['properties']['neighbourhood']
        values = stats_by_neighbourhood.get(name, {})
        features.append({
            'name': name,
            'coordinates': feature['geometry']['coordinates'],
            'median': float(values['median']) if pd.notna(values.get('median')) else None,
            'sales': int(values['sales']) if pd.notna(values.get('sales')) else 0,
        })

    if mode == 'Individual sales':
        frame = data.dropna(subset=['latitude', 'longitude', 'price'])
        if view and view.get('bounds'):
            bounds = view['bounds']
            frame = frame[
                frame.latitude.between(bounds['south'], bounds['north'])
                & frame.longitude.between(bounds['west'], bounds['east'])
            ]
        total = len(frame)
        visible = (
            frame.sample(DISPLAY_POINT_LIMIT, random_state=42)
            if total > DISPLAY_POINT_LIMIT else frame
        )
        points = [
            [
                float(row.latitude),
                float(row.longitude),
                float(row.price),
                str(row.address),
                str(row.neighbourhood),
                int(row.Index),
                serializable_sale_value(row.close_date),
                serializable_sale_value(row.property_class),
                serializable_sale_value(row.bedrooms),
                serializable_sale_value(row.bathrooms),
                serializable_sale_value(row.living_area),
                serializable_sale_value(row.lot_size),
                serializable_sale_value(row.year_built),
            ]
            for row in visible.itertuples()
        ]
    else:
        total = 0
        points = []
    price_low, price_high = quantile(data.price, .05), quantile(data.price, .95)
    median_low, median_high = quantile(stats['median'], .05), quantile(stats['median'], .95)
    return {
        'neighbourhoods': features,
        'points': points,
        'total': total,
        'full_bounds': geo_bounds(geo),
        'view': view,
        'selected': selected,
        'median_range': [
            float(median_low) if pd.notna(median_low) else 0,
            float(median_high) if pd.notna(median_high) else 1,
        ],
        'sales_range': [
            float(price_low) if pd.notna(price_low) else 0,
            float(price_high) if pd.notna(price_high) else 1,
        ],
        'color_scale': SCALE,
    }


def monthly(data, months):
    stats = summary(data, 'month').reindex(months)
    fig = make_subplots(specs=[[{'secondary_y': True}]])
    fig.add_trace(go.Bar(x=months,y=stats.sales.fillna(0),name='Sales',marker_color=COLORS[0],opacity=.5),secondary_y=True)
    fig.add_trace(go.Scatter(x=months,y=stats['median'].where(stats.sales>=10),name='Median price',mode='lines+markers',line_color=COLORS[1]),secondary_y=False)
    fig.update_yaxes(tickprefix='$', rangemode='tozero', secondary_y=False)
    fig.update_yaxes(title_text='Sales', rangemode='tozero', secondary_y=True)
    return fig


def ranking(data, highest, selected):
    stats = summary(data,'neighbourhood',15).sort_values('median',ascending=not highest).head(12).reset_index()
    fig = go.Figure(go.Bar(x=stats['median'],y=stats.neighbourhood,orientation='h',
        marker_color=[COLORS[0] if n==selected else COLORS[1] for n in stats.neighbourhood],
        customdata=stats[['neighbourhood','sales']],hovertemplate='%{y}<br>$%{x:,.0f}<br>Sales: %{customdata[1]}<extra></extra>'))
    return fig.update_yaxes(autorange='reversed').update_xaxes(tickprefix='$')


def distribution(data):
    bins = (data.price // 100000).clip(0,15).astype(int).value_counts().reindex(range(16),fill_value=0)
    labels = [f'${i*100}K' for i in range(10)] + [f'${i/10:.1f}M' for i in range(10, 15)] + ['$1.5M+']
    return go.Figure(go.Bar(x=labels,y=bins,marker_color=COLORS[0])).update_yaxes(title='Sales')


def property_classes(data):
    stats = summary(data,'property_class',10).sort_values('median',ascending=True).reset_index()
    return px.bar(stats,x='median',y='property_class',orientation='h',hover_data=['sales'],labels={'median':'Median price','property_class':''}).update_xaxes(tickprefix='$')


def chart_range(values):
    low, high = float(values.min()), float(values.max())
    padding = max((high - low) * .03, abs(high) * .01, 1)
    return low - padding, high + padding


def scatter_data(data, variable, view):
    valid = data[data[variable].gt(0)]
    rho = valid[variable].rank().corr(valid.price.rank()) if len(valid)>=10 else np.nan
    eligible = valid[(valid.price < 2e6) & (valid[variable] <= quantile(valid[variable], .99))]
    if eligible.empty:
        return {
            'points': [], 'total': 0, 'rho': rho, 'valid_count': len(valid),
            'full_bounds': {'xMin': 0, 'xMax': 1, 'yMin': 0, 'yMax': 1},
            'view': None,
        }

    x_min, x_max = chart_range(eligible[variable])
    y_min, y_max = chart_range(eligible.price)
    full_bounds = {'xMin': x_min, 'xMax': x_max, 'yMin': y_min, 'yMax': y_max}
    current_view = view or full_bounds
    current_view = {
        'xMin': max(x_min, float(current_view['xMin'])),
        'xMax': min(x_max, float(current_view['xMax'])),
        'yMin': max(y_min, float(current_view['yMin'])),
        'yMax': min(y_max, float(current_view['yMax'])),
    }
    if current_view['xMin'] >= current_view['xMax'] or current_view['yMin'] >= current_view['yMax']:
        current_view = full_bounds

    visible = eligible[
        eligible[variable].between(current_view['xMin'], current_view['xMax'])
        & eligible.price.between(current_view['yMin'], current_view['yMax'])
    ]
    displayed = (
        visible.sample(DISPLAY_POINT_LIMIT, random_state=42)
        if len(visible) > DISPLAY_POINT_LIMIT else visible
    )
    points = [
        {
            'x': float(getattr(row, variable)),
            'sale': sale_details_record(int(row.Index), row),
        }
        for row in displayed.itertuples()
    ]
    return {
        'points': points,
        'total': len(visible),
        'rho': rho,
        'valid_count': len(valid),
        'full_bounds': full_bounds,
        'view': current_view,
    }


def accessibility(data):
    fig = go.Figure()
    bands = ['0–19','20–39','40–59','60–79','80–100']
    for score,color in zip(SCORES,COLORS):
        groups = data.assign(band=(data[score]//20).clip(upper=4))
        stats = summary(groups,'band',5).reindex(range(5))
        fig.add_bar(x=bands,y=stats['median'],name=LABELS[score],marker_color=color)
    return fig.update_layout(barmode='group').update_yaxes(tickprefix='$')


def outliers(data):
    rows = data.dropna(subset=['typical_price']).copy()
    rows['price_ratio'] = rows.price / rows.typical_price
    rows = rows.sort_values('price_ratio',ascending=False)
    rows = pd.concat([rows.head(6),rows.tail(6).iloc[::-1]])
    rows = rows.loc[~rows.index.duplicated()]
    return rows[['address','neighbourhood','property_class','price','typical_price','price_ratio']]


def chart(fig, key, selectable=False):
    fig.update_layout(
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        font=dict(family='Arial, sans-serif', size=12),
        height=350,
        margin=dict(l=10, r=10, t=15, b=10),
        legend=dict(orientation='h', yanchor='bottom', y=1.02, xanchor='left', x=0),
    )
    if selectable:
        return st.plotly_chart(
            fig, key=key, theme='streamlit', on_select='rerun', selection_mode='points'
        )
    st.plotly_chart(fig, key=key, theme='streamlit')


def apply_map_selection(data):
    selection = st.session_state.get('interactive_map')
    if not isinstance(selection, dict):
        return
    event_id = selection.get('eventId')
    if not event_id or event_id == st.session_state.get('_last_map_selection'):
        return
    event = selection.get('event')
    if event == 'select_neighbourhood':
        neighbourhood = selection.get('neighbourhood')
        if neighbourhood in set(data.neighbourhood.dropna().unique()):
            current = st.session_state.get('nb', 'All')
            st.session_state['nb'] = 'All' if current == neighbourhood else neighbourhood
    elif event == 'select_sale':
        sale = selection.get('sale')
        if isinstance(sale, dict) and sale.get('id') in data.index:
            current = st.session_state.get('pinned_sale')
            st.session_state['pinned_sale'] = (
                None if current and current.get('id') == sale.get('id') else sale
            )
        else:
            return
    else:
        return
    st.session_state['_last_map_selection'] = event_id


def focus_map_on_sale(row):
    radius_lat = 0.02
    radius_lon = 0.03
    map_state = st.session_state.get('interactive_map') or {}
    map_state = dict(map_state) if isinstance(map_state, dict) else {}
    map_state['view'] = {
        'bounds': {
            'south': float(row.latitude) - radius_lat,
            'north': float(row.latitude) + radius_lat,
            'west': float(row.longitude) - radius_lon,
            'east': float(row.longitude) + radius_lon,
        }
    }
    st.session_state['interactive_map'] = map_state


def apply_scatter_selection(data, variable):
    if not variable:
        return
    state = st.session_state.get(f'interactive_scatter_{variable}')
    if not isinstance(state, dict) or state.get('event') != 'select_sale':
        return
    event_id = state.get('eventId')
    if not event_id or event_id == st.session_state.get('_last_scatter_selection_event'):
        return
    sale = state.get('sale')
    sale_id = sale.get('id') if isinstance(sale, dict) else None
    if sale_id not in data.index:
        return

    current = st.session_state.get('pinned_sale')
    if current and current.get('id') == sale_id:
        st.session_state['pinned_sale'] = None
        st.session_state['_map_focus_sale_id'] = None
    else:
        selected_sale = data.loc[sale_id]
        st.session_state['pinned_sale'] = sale_details_record(sale_id, selected_sale)
        st.session_state['_map_focus_sale_id'] = sale_id
        st.session_state['_incremental_map_selection'] = True
        focus_map_on_sale(selected_sale)
    st.session_state['_last_scatter_selection_event'] = event_id


def apply_unusual_transaction_selection(data):
    state = st.session_state.get('unusual_transactions')
    if not isinstance(state, dict):
        return
    selection = state.get('selection', {})
    rows = selection.get('rows', []) if isinstance(selection, dict) else []
    row_ids = st.session_state.get('_unusual_transaction_ids', [])
    if not rows:
        previous_sale_id = st.session_state.pop('_last_unusual_transaction_id', None)
        if previous_sale_id is not None:
            pinned_sale = st.session_state.get('pinned_sale')
            if pinned_sale and pinned_sale.get('id') == previous_sale_id:
                st.session_state['pinned_sale'] = None
            if st.session_state.get('_map_focus_sale_id') == previous_sale_id:
                st.session_state['_map_focus_sale_id'] = None
        return
    if rows[0] >= len(row_ids):
        return
    sale_id = row_ids[rows[0]]
    if sale_id == st.session_state.get('_last_unusual_transaction_id'):
        return
    if sale_id not in data.index:
        return
    st.session_state['_last_unusual_transaction_id'] = sale_id
    st.session_state['_map_focus_sale_id'] = sale_id
    st.session_state['_incremental_map_selection'] = True
    sale = data.loc[sale_id]
    st.session_state['pinned_sale'] = sale_details_record(sale_id, sale)
    focus_map_on_sale(sale)


def main():
    st.set_page_config(page_title='Edmonton Housing Sales', layout='wide')
    st.markdown(DASHBOARD_CSS, unsafe_allow_html=True)
    data,geo = load_data()
    apply_map_selection(data)
    apply_scatter_selection(data, st.session_state.get('scatter_variable'))
    apply_unusual_transaction_selection(data)
    st.title('Edmonton Housing Sales')
    st.caption(f'{len(data):,} sales closed Dec 2025 to Sep 2026. No July 2026 sales appear in the data. Two earlier sales are excluded.')
    base,filtered,selected = filters(data)
    st.caption(f'Showing {len(filtered):,} of {len(data):,} sales with the current filters.')
    kpis(filtered)
    with st.container(border=True):
        st.subheader('Sales map')
        mode = st.radio(
            'Map view',
            ['Neighbourhood median price', 'Individual sales'],
            horizontal=True,
            label_visibility='collapsed',
            key='map_mode',
        )
        st.caption(
            'Use Pan to move around, or Select to inspect and pin sale markers; clicking a neighbourhood filters it. '
            'Scroll to zoom. In Individual sales mode, up to '
            f'{DISPLAY_POINT_LIMIT:,} sales are shown on the map per view.'
        )
        map_state = st.session_state.get('interactive_map') or {}
        map_view = map_state.get('view')
        incremental_selection = st.session_state.pop(
            '_incremental_map_selection', False
        )
        previous_payload = st.session_state.get('_map_payload_state')
        previous_index = (
            previous_payload.get('index')
            if isinstance(previous_payload, dict) else None
        )
        same_data = isinstance(previous_index, pd.Index) and previous_index.equals(base.index)
        view_signature = map_view if mode == 'Individual sales' else None
        payload_changed = (
            not same_data
            or previous_payload.get('mode') != mode
            or previous_payload.get('view') != view_signature
        ) if isinstance(previous_payload, dict) else True
        cached_map_data = st.session_state.get('_map_data_cache')
        update_map_data = (
            cached_map_data is None
            or not same_data
            or (payload_changed and not incremental_selection)
        )
        if update_map_data:
            map_data = map_plot_data(base, geo, mode, selected, map_view)
            st.session_state['_map_data_cache'] = map_data
        else:
            map_data = cached_map_data
        st.session_state['_map_payload_state'] = {
            'mode': mode,
            'index': base.index.copy(),
            'view': view_signature,
        }
        pinned_sale = st.session_state.get('pinned_sale')
        INTERACTIVE_CHART(
            kind='map',
            mode=mode,
            neighbourhoods=map_data['neighbourhoods'] if update_map_data else None,
            points=map_data['points'] if update_map_data else None,
            total=map_data['total'],
            fullBounds=map_data['full_bounds'],
            view=map_view,
            selected=selected,
            pinnedSale=pinned_sale,
            focusSaleId=st.session_state.get('_map_focus_sale_id'),
            pointLimit=DISPLAY_POINT_LIMIT,
            medianRange=map_data['median_range'],
            salesRange=map_data['sales_range'],
            colorScale=map_data['color_scale'],
            height=500,
            key='interactive_map',
            default=None,
        )
    if filtered.empty:
        st.info('No sales match these filters. Adjust a filter or reset to see results.')
    month_values = data.month.dropna()
    months = pd.period_range(month_values.min(), month_values.max(), freq='M').astype(str).tolist()
    with st.container(key='reorderable_views'):
        with st.container(border=True, key='panel_monthly'):
            panel_heading('Median price and sales volume by month', 'monthly')
            st.caption('Median price requires at least 10 sales per month.')
            chart(monthly(filtered, months), 'monthly')
        with st.container(border=True, key='panel_ranking'):
            panel_heading('Neighbourhood ranking', 'ranking')
            highest = st.radio(
                'Ranking',
                ['Highest median', 'Lowest median'],
                horizontal=True,
                label_visibility='collapsed',
            ) == 'Highest median'
            st.caption('Top 12 neighbourhoods with at least 15 sales.')
            chart(ranking(base, highest, selected), 'ranking')
        with st.container(border=True, key='panel_distribution'):
            panel_heading('Price distribution', 'distribution')
            st.caption('Sales per $100K band.')
            chart(distribution(filtered), 'distribution')
        with st.container(border=True, key='panel_classes'):
            panel_heading('Median price by property class', 'classes')
            st.caption('At least 10 sales per class.')
            chart(property_classes(filtered), 'classes')
        with st.container(border=True, key='panel_scatter'):
            panel_heading('Price vs property characteristics', 'scatter')
            variable = st.selectbox(
                'Characteristic',
                ['living_area','lot_size','year_built','bedrooms','bathrooms',*SCORES],
                format_func=LABELS.get,
                key='scatter_variable',
            )
            scatter_key = f'interactive_scatter_{variable}'
            scatter_state = st.session_state.get(scatter_key) or {}
            chart_data = scatter_data(filtered, variable, scatter_state.get('view'))
            rho = chart_data['rho']
            st.caption(
                f"Spearman correlation: {rho:.2f}; {chart_data['valid_count']:,} positive "
                f"recorded values. Up to {DISPLAY_POINT_LIMIT:,} sales are shown in the scatterplot's visible area. "
                'Use the Pan/Select controls; hover for property details and select a point to pin it on the map.'
            )
            pinned_sale = st.session_state.get('pinned_sale')
            pinned_sale_value = None
            if pinned_sale and pinned_sale.get('id') in data.index:
                pinned_sale_value = serializable_sale_value(
                    data.loc[pinned_sale['id'], variable]
                )
            INTERACTIVE_CHART(
                kind='scatter',
                variable=variable,
                xLabel=LABELS[variable],
                points=chart_data['points'],
                total=chart_data['total'],
                fullBounds=chart_data['full_bounds'],
                view=chart_data['view'],
                pinnedSale=pinned_sale,
                pinnedSaleValue=pinned_sale_value,
                pointLimit=DISPLAY_POINT_LIMIT,
                height=390,
                key=scatter_key,
                default=None,
            )
        with st.container(border=True, key='panel_accessibility'):
            panel_heading('Median price by accessibility score', 'accessibility')
            st.caption('Walk, transit and bike score bands with at least 5 sales.')
            chart(accessibility(filtered), 'accessibility')
    st.html(PANEL_REORDER_SCRIPT, unsafe_allow_javascript=True)
if __name__ == '__main__':
    main()
