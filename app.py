"""AstroExplorer: exploratory analysis of astronomical time series."""
from pathlib import Path
import pandas as pd
import numpy as np
import plotly.express as px
import streamlit as st
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL


def clean_observations(data):
    """Keep finite numeric observations, sorted by observation day."""
    result = data.copy()
    for name in ('day', 'flux'):
        result[name] = pd.to_numeric(result[name], errors='coerce')
    return result.replace([np.inf, -np.inf], np.nan).dropna(subset=['day', 'flux']).sort_values('day').reset_index(drop=True)


def robust_threshold(values, k=3):
    """Lower threshold from median and scaled MAD; undefined if MAD is zero."""
    median = values.median()
    mad = (values - median).abs().median()
    return median, mad, median - k * 1.4826 * mad if mad > 0 else None


def add_moving_median(data, window):
    result = data.copy()
    result['moving_median'] = result['flux'].rolling(window, center=True, min_periods=1).median()
    result['residual'] = result['flux'] - result['moving_median']
    return result


def fold_phase(data, period, t0):
    result = data.copy()
    result['phase'] = ((result['day'] - t0) % period) / period
    result['cycle'] = ((result['day'] - t0) // period).astype(int).astype(str)
    return result


st.set_page_config(page_title='AstroExplorer', page_icon='🪐', layout='wide')
st.title('AstroExplorer')
st.write('Robust analysis of astronomical time series')
st.caption('Exploratory analysis only. A brightness dip is not proof of an exoplanet. The bundled Kepler data use dimensionless normalized flux; time is in days. For the hosted demo, use CSV file (no database required).')

# Data source: local PostgreSQL or portable CSV (no database required).
data_dir = Path(__file__).resolve().parent / 'data'
bundled = data_dir / 'kepler10_real.csv'
if not bundled.is_file():
    bundled = data_dir / 'observations.csv'
source = st.sidebar.radio('Data source', ['Local PostgreSQL', 'CSV file'], index=1 if bundled.is_file() else 0)

if source == 'Local PostgreSQL':
    password = st.sidebar.text_input('PostgreSQL password', type='password')
    if not password:
        st.info('Start Docker and enter your PostgreSQL password in the sidebar.')
        st.stop()
    engine = create_engine(URL.create('postgresql+psycopg', username='student', password=password, host='127.0.0.1', port=5432, database='hackathon'), connect_args={'connect_timeout': 5})
    try:
        stars = pd.read_sql(text('SELECT star_id, name, telescope FROM stars WHERE star_id IN (1, 2, 3) ORDER BY star_id'), engine)
        if stars.empty:
            st.warning('No stars found.')
            st.stop()
        selected_id = st.sidebar.selectbox('Select a star', stars['star_id'].tolist(), format_func=lambda i: str(stars.loc[stars['star_id'] == i, 'name'].iloc[0]))
        selected_name = str(stars.loc[stars['star_id'] == selected_id, 'name'].iloc[0])
        obs_df = pd.read_sql(text('SELECT day, flux FROM observations WHERE star_id = :star_id ORDER BY day'), engine, params={'star_id': int(selected_id)})
    except Exception:
        st.error('Database connection or query failed. Check Docker, the database password and the database schema.')
        st.stop()
    finally:
        engine.dispose()
else:
    upload = st.sidebar.file_uploader('Upload a CSV with day and flux columns', type='csv')
    if upload is None and not bundled.is_file():
        st.info('Upload an observations CSV file to begin.')
        st.stop()
    try:
        obs_df = pd.read_csv(upload if upload is not None else bundled)
    except Exception:
        st.error('Could not read the CSV. Use a comma-separated UTF-8 file.')
        st.stop()
    if not {'day', 'flux'}.issubset(obs_df.columns):
        st.error('The CSV must contain day and flux columns.')
        st.stop()
    if 'star_id' in obs_df.columns and obs_df['star_id'].notna().any():
        ids = obs_df['star_id'].dropna().unique().tolist()
        def star_label(i):
            names = obs_df.loc[obs_df['star_id'] == i, 'name'].dropna() if 'name' in obs_df else []
            return f'{list(names)[0]} (ID {i})' if len(names) else str(i)
        selected_id = st.sidebar.selectbox('Select a star', ids, format_func=star_label)
        selected_name = star_label(selected_id)
        obs_df = obs_df[obs_df['star_id'] == selected_id]
    else:
        selected_name = 'Uploaded observations' if upload is not None else 'Bundled observations'

# No assumption is made about the provenance of the existing data.
if 'source' in obs_df.columns:
    st.caption('Source label: ' + '; '.join(obs_df['source'].dropna().astype(str).unique()[:3]))
else:
    st.caption('Data provenance: verify the source before making scientific claims. The local sample database contains synthetic light curves.')
if not {'day', 'flux'}.issubset(obs_df.columns):
    st.error('Missing day or flux column.')
    st.stop()
raw_count = len(obs_df)
obs_df = clean_observations(obs_df)
if obs_df.empty:
    st.warning('No valid numeric observations.')
    st.stop()
if raw_count != len(obs_df):
    st.caption(f'Excluded {raw_count - len(obs_df)} invalid observations.')
st.header(selected_name)
flux = obs_df['flux']

# Descriptive statistics and global MAD detection.
st.subheader('Statistical Analysis')
st.caption('Statistics use all valid observations for the selected star, not phase bins. Flux statistics have the same units as the input flux (dimensionless for the bundled dataset).')
c1, c2, c3, c4 = st.columns(4)
c1.metric('Average flux', f'{flux.mean():.5f}')
c2.metric('Minimum flux', f'{flux.min():.5f}')
c3.metric('Maximum flux', f'{flux.max():.5f}')
c4.metric('Observations', len(obs_df))
median, mad, auto_threshold = robust_threshold(flux)
c1, c2, c3 = st.columns(3)
c1.metric('Median flux', f'{median:.5f}')
c2.metric('Standard deviation', f'{flux.std(ddof=0):.5f}')
c3.metric('MAD', f'{mad:.5f}')
st.latex(r'T=M-3\cdot1.4826\cdot MAD')
if auto_threshold is not None:
    auto_anomalies = obs_df[flux < auto_threshold]
    st.metric('Automatic lower threshold', f'{auto_threshold:.5f}')
    st.metric('Automatically flagged observations', len(auto_anomalies))
    with st.expander('Automatic detection results'):
        st.dataframe(auto_anomalies)
else:
    st.info('MAD is zero; automatic threshold is not informative.')

# Manual threshold assumes a reference flux of 1.
st.subheader('Light Curve and Manual Detection')
drop = st.slider('Brightness drop from reference flux 1 (%)', 0.1, 5.0, 1.0, 0.1)
threshold = 1 - drop / 100
anomalies = obs_df[flux < threshold]
st.metric('Manually flagged observations', len(anomalies))
st.caption('The manual threshold assumes flux is normalized to approximately 1.')
fig = px.line(obs_df, x='day', y='flux', markers=True, title=f'Light curve: {selected_name}', labels={'day': 'Observation day', 'flux': 'Flux (normalized for bundled data)'})
fig.add_hline(y=threshold, line_dash='dash', line_color='orange', annotation_text='Manual threshold')
fig.add_scatter(x=anomalies['day'], y=anomalies['flux'], mode='markers', marker=dict(color='red', size=10), name='Flagged observations')
st.plotly_chart(fig)

# Local baseline and residuals.
st.subheader('Moving Median and Residual Analysis')
window = st.slider('Median window (observations)', 3, 301, 5, 2)
analysis_df = add_moving_median(obs_df, window)
st.caption('Centered median of neighboring observations; shorter windows at the edges. A wide dip can be absorbed by the baseline.')
st.plotly_chart(px.line(analysis_df, x='day', y=['flux', 'moving_median'], title='Original flux vs moving median'))
st.latex(r'r_i=F_i-M_i')
rmedian, rmad, rthreshold = robust_threshold(analysis_df['residual'])
analysis_df['residual_flag'] = False
rfig = px.line(analysis_df, x='day', y='residual', markers=True, title='Residual light curve')
rfig.add_hline(y=0, line_dash='dot')
if rthreshold is not None:
    analysis_df['residual_flag'] = analysis_df['residual'] < rthreshold
    flagged = analysis_df[analysis_df['residual_flag']]
    rfig.add_hline(y=rthreshold, line_dash='dash', line_color='orange')
    rfig.add_scatter(x=flagged['day'], y=flagged['residual'], mode='markers', marker=dict(color='red', size=10), name='Residual anomalies')
    st.metric('Residual anomalies (3 scaled MAD)', len(flagged))
else:
    st.info('Residual MAD is zero; automatic residual detection is unavailable.')
st.plotly_chart(rfig)

# Phase folding: known ephemeris for validation, or a user-selected hypothesis.
st.subheader('Periodicity Analysis — Phase Folding')
has_bjd = 'time_bjd_tdb' in analysis_df and pd.to_numeric(
    analysis_df['time_bjd_tdb'], errors='coerce'
).notna().all()
is_kepler10 = has_bjd and str(selected_id if 'selected_id' in locals() else '').lower() == 'kepler-10'
modes = ['Custom period']
if is_kepler10:
    modes.insert(0, 'Kepler-10 b — published ephemeris')
mode = st.radio('Period mode', modes)
known = mode.startswith('Kepler-10 b')
if known:
    period = 0.837495
    t0 = 2454964.57375
    t = pd.to_numeric(analysis_df['time_bjd_tdb'])
    st.caption('Batalha et al. (2011): P = 0.837495 d, mid-transit epoch = 2454964.57375 BJD, duration = 1.811 h.')
else:
    period = st.number_input('Candidate period (days)', min_value=0.01,
                             max_value=1000.0, value=10.0, step=0.0001, format='%.6f')
    t0 = st.number_input('Reference day (t0)', value=float(analysis_df['day'].min()), format='%.6f')
    t = analysis_df['day']
phase_df = analysis_df.copy()
phase_df['phase'] = ((t - t0 + period / 2) % period) / period - 0.5
phase_df['cycle'] = np.floor((t - t0 + period / 2) / period).astype(int)
st.latex(r'\phi_i=\frac{(t_i-t_0+P/2)\bmod P}{P}-0.5')
# Use a separate longer baseline for transit analysis to reduce attenuation of dips.
fold_window = st.slider('Phase analysis median window (observations)', 3, 301,
                        97 if known else 11, 2)
phase_df['phase_baseline'] = phase_df['flux'].rolling(fold_window, center=True, min_periods=1).median()
phase_df['phase_residual_ppm'] = (phase_df['flux'] - phase_df['phase_baseline']) * 1e6
bins = st.slider('Phase bins', 10, 100, 20, 10)
edges = np.linspace(-0.5, 0.5, bins + 1)
phase_df['phase_bin'] = pd.cut(phase_df['phase'], edges, include_lowest=True, labels=False)
binned = phase_df.groupby('phase_bin', observed=True)['phase_residual_ppm'].agg(['mean','count']).reset_index()
binned['phase_center'] = -0.5 + (binned['phase_bin'] + 0.5) / bins
fig = px.scatter(phase_df, x='phase', y='phase_residual_ppm', opacity=0.25,
                 labels={'phase_residual_ppm': 'Residual flux (ppm)', 'phase': 'Orbital phase'},
                 title='Phase-folded residuals and binned means')
fig.add_scatter(x=binned['phase_center'], y=binned['mean'], mode='lines+markers',
                name='Phase-bin mean', line=dict(color='orange', width=3))
fig.add_vline(x=0, line_dash='dot')
st.plotly_chart(fig)
if known:
    half_width = 1.811 / 24 / 2 / period
    in_transit = phase_df['phase'].abs() <= half_width
    out_transit = phase_df['phase'].abs() >= 0.1
    if in_transit.any() and out_transit.any():
        depth = (phase_df.loc[out_transit, 'phase_residual_ppm'].mean()
                 - phase_df.loc[in_transit, 'phase_residual_ppm'].mean())
        a, b = st.columns(2)
        a.metric('Estimated depth (ppm)', f'{depth:.2f}')
        b.metric('Published depth (ppm)', '152 ± 4')
        st.caption(f'In-transit points: {in_transit.sum()}; out-of-transit points: {out_transit.sum()}. '
                   'Difference of mean residuals, using published duration and excluding the intermediate phase region. '
                   'No uncertainty estimate or transit-model fit; sensitive to detrending and window choice.')
    st.markdown('Data: [MAST Kepler archive](https://archive.stsci.edu/kepler/). Reference: [Batalha et al. (2011)](https://doi.org/10.1088/0004-637X/729/1/27). '
                'Reproduction of a known signal, not an independent planet discovery.')
else:
    st.caption('The period is a user-selected hypothesis. Folding is not an independent period search.')
with st.expander('Phase bin summary'):
    st.caption('phase_bin = interval index; mean = mean residual in ppm; count = number of observations; phase_center = dimensionless midpoint. Bins group the observations; they do not replace them.')
    st.dataframe(binned)

# Export observations and derived results.
st.subheader('Data and Export')
with st.expander('View analysis table'):
    st.dataframe(phase_df)
st.download_button('Download analysis (CSV)', phase_df.to_csv(index=False).encode('utf-8'), file_name='astroexplorer_analysis.csv', mime='text/csv')
