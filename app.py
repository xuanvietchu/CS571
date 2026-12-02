"""Interactive Edmonton housing dashboard. Run: streamlit run app.py."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

ROOT = Path(__file__).resolve().parent
SCORES = ['walk_score', 'transit_score', 'bike_score']
LABELS = {c: c.replace('_', ' ').title() for c in [*SCORES, 'living_area',
          'lot_size', 'year_built', 'bedrooms', 'bathrooms', 'price', 'property_class']}
COLORS = ['#2f6fed', '#e8873a', '#2e9d6a']
SCALE = [[0, '#3b6fe0'], [1/3, '#3fc1a5'], [2/3, '#f2d14b'], [1, '#e5533d']]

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
</style>
"""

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
    })
    in_period = close_dates.ge(pd.Timestamp('2025-12-01', tz='UTC')) & close_dates.lt(
        pd.Timestamp('2026-10-01', tz='UTC')
    )
    sales = sales.loc[in_period & sales.price.notna()].copy()
    sales['month'] = close_dates.loc[sales.index].dt.strftime('%Y-%m')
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


def filters(data):
    with st.container(border=True):
        heading, reset = st.columns([5, 1])
        with heading:
            st.markdown('#### Refine sales')
        with reset:
            reset_clicked = st.button('Reset filters')
        if reset_clicked:
            for key in ['cls', 'bed', 'bath', 'minimum', 'maximum', 'nb', *SCORES]:
                st.session_state.pop(key, None)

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
        with st.expander('Accessibility score filters'):
            score_cols = st.columns(3)
            limits = {
                score: column.slider(
                    'Minimum ' + LABELS[score], 0, 100, 0, key=score
                )
                for score, column in zip(SCORES, score_cols)
            }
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
    base = data[mask]
    return base, base if nb == 'All' else base[base.neighbourhood.eq(nb)], nb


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


def sales_map(data, geo, mode, selected):
    stats = summary(data, 'neighbourhood', 3)
    polygons = pd.DataFrame([{'id': f['id'], 'neighbourhood': f['properties']['neighbourhood']} for f in geo['features']])
    polygons = polygons.join(stats, on='neighbourhood')
    fig = go.Figure()
    common = dict(geojson=geo, locations=polygons.id, featureidkey='id', marker_line_width=.5)
    fig.add_trace(go.Choropleth(**common, z=np.zeros(len(polygons)), colorscale=[[0,'#dce1e8'],[1,'#dce1e8']], showscale=False, hoverinfo='skip'))
    if mode == 'Neighbourhood median price':
        low, high = quantile(stats['median'], .05), quantile(stats['median'], .95)
        if not stats.empty:
            fig.add_trace(go.Choropleth(**common, z=polygons['median'], text=polygons.neighbourhood,
                customdata=polygons[['neighbourhood','sales']], colorscale=SCALE, zmin=low, zmax=max(high,low+1),
                colorbar_title='Price ($)', hovertemplate='%{text}<br>Median: $%{z:,.0f}<br>Sales: %{customdata[1]}<extra></extra>'))
    else:
        low, high = quantile(data.price,.05), quantile(data.price,.95)
        if not data.empty:
            fig.add_trace(go.Scattergeo(lat=data.latitude, lon=data.longitude, text=data.address,
                customdata=data[['neighbourhood','price']], mode='markers', marker=dict(size=4, color=data.price,
                colorscale=SCALE, cmin=low, cmax=max(high,low+1), showscale=True, colorbar_title='Price ($)',
                opacity=np.where(data.neighbourhood.eq(selected) | (selected=='All'), .85, .15)),
                hovertemplate='%{text}<br>%{customdata[0]}<br>$%{customdata[1]:,.0f}<extra></extra>'))
    if selected != 'All':
        ids = polygons[polygons.neighbourhood.eq(selected)].id
        fig.add_trace(go.Choropleth(geojson=geo, locations=ids, z=[0]*len(ids), colorscale=[[0,'rgba(0,0,0,0)'],[1,'rgba(0,0,0,0)']], marker_line_color='#202020', marker_line_width=2, showscale=False, hoverinfo='skip'))
    fig.update_geos(fitbounds='locations', visible=False, projection_type='mercator')
    fig.update_layout(height=500, margin=dict(l=0,r=0,t=0,b=0), showlegend=False)
    return fig


def monthly(data, months):
    stats = summary(data, 'month').reindex(months)
    fig = make_subplots(specs=[[{'secondary_y': True}]])
    fig.add_trace(go.Bar(x=months,y=stats.sales.fillna(0),name='Sales',marker_color=COLORS[0],opacity=.5),secondary_y=True)
    fig.add_trace(go.Scatter(x=months,y=stats['median'].where(stats.sales>=10),name='Median price',mode='lines+markers',line_color=COLORS[1]),secondary_y=False)
    fig.update_yaxes(tickprefix='$',secondary_y=False)
    fig.update_yaxes(title_text='Sales',secondary_y=True)
    return fig


def ranking(data, highest, selected):
    stats = summary(data,'neighbourhood',15).sort_values('median',ascending=not highest).head(12).reset_index()
    fig = go.Figure(go.Bar(x=stats['median'],y=stats.neighbourhood,orientation='h',
        marker_color=[COLORS[0] if n==selected else COLORS[1] for n in stats.neighbourhood],
        customdata=stats[['neighbourhood','sales']],hovertemplate='%{y}<br>$%{x:,.0f}<br>Sales: %{customdata[1]}<extra></extra>'))
    return fig.update_yaxes(autorange='reversed').update_xaxes(tickprefix='$')


def distribution(data):
    bins = (data.price // 100000).clip(0,15).astype(int).value_counts().reindex(range(16),fill_value=0)
    labels = [f'${i*100}K' for i in range(15)]+['$1.5M+']
    return go.Figure(go.Bar(x=labels,y=bins,marker_color=COLORS[0])).update_yaxes(title='Sales')


def property_classes(data):
    stats = summary(data,'property_class',10).sort_values('median',ascending=True).reset_index()
    return px.bar(stats,x='median',y='property_class',orientation='h',hover_data=['sales'],labels={'median':'Median price','property_class':''}).update_xaxes(tickprefix='$')


def scatter(data, variable):
    valid = data[data[variable].gt(0)]
    rho = valid[variable].rank().corr(valid.price.rank()) if len(valid)>=10 else np.nan
    sample = valid[(valid.price<2e6)&(valid[variable]<=quantile(valid[variable],.99))]
    sample = sample.sample(min(1200,len(sample)),random_state=42)
    fig = px.scatter(sample,x=variable,y='price',labels=LABELS,opacity=.6)
    fig.update_yaxes(tickprefix='$')
    return fig, rho, len(valid)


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


def main():
    st.set_page_config(page_title='Edmonton Housing Sales', layout='wide')
    st.markdown(DASHBOARD_CSS, unsafe_allow_html=True)
    data,geo = load_data()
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
        )
        st.caption('Explore geographic price patterns. Zoom, pan and hover for details.')
        st.plotly_chart(sales_map(base, geo, mode, selected), key='map')
    if filtered.empty:
        st.info('No sales match these filters. Adjust a filter or reset to see results.')
    month_values = data.month.dropna()
    months = pd.period_range(month_values.min(), month_values.max(), freq='M').astype(str).tolist()
    left,right = st.columns(2)
    with left:
        with st.container(border=True):
            st.subheader('Median price and sales volume by month')
            st.caption('Median price requires at least 10 sales per month.')
            chart(monthly(filtered,months),'monthly')
    with right:
        with st.container(border=True):
            st.subheader('Neighbourhood ranking')
            highest = st.radio(
                'Ranking',
                ['Highest median', 'Lowest median'],
                horizontal=True,
                label_visibility='collapsed',
            ) == 'Highest median'
            st.caption('Top 12 neighbourhoods with at least 15 sales.')
            chart(ranking(base,highest,selected),'ranking')
    left,right = st.columns(2)
    with left:
        with st.container(border=True):
            st.subheader('Price distribution')
            st.caption('Sales per $100K band.')
            chart(distribution(filtered),'distribution')
    with right:
        with st.container(border=True):
            st.subheader('Median price by property class')
            st.caption('At least 10 sales per class.')
            chart(property_classes(filtered),'classes')
    left,right = st.columns(2)
    with left:
        with st.container(border=True):
            st.subheader('Price vs property characteristics')
            variable = st.selectbox(
                'Characteristic',
                ['living_area','lot_size','year_built','bedrooms','bathrooms',*SCORES],
                format_func=LABELS.get,
            )
            fig,rho,n = scatter(filtered,variable)
            st.caption(f'Spearman correlation: {rho:.2f}; {n:,} positive recorded values. Plot shows up to 1,200 sales below $2M and the 99th percentile of the characteristic.')
            chart(fig,'scatter')
    with right:
        with st.container(border=True):
            st.subheader('Median price by accessibility score')
            st.caption('Walk, transit and bike score bands with at least 5 sales.')
            chart(accessibility(filtered),'accessibility')
    with st.container(border=True):
        st.subheader('Unusual transactions')
        st.caption('Compared with the full dataset median for the same neighbourhood and class (at least 10 sales).')
        st.dataframe(outliers(filtered),hide_index=True,column_config={'price':st.column_config.NumberColumn('Sale price',format='dollar'),'typical_price':st.column_config.NumberColumn('Typical price',format='dollar'),'price_ratio':st.column_config.NumberColumn('Price vs typical',format='%.2fx')})

if __name__ == '__main__':
    main()
