# AstroExplorer

Exploratory robust analysis of astronomical time series. The hosted demo uses the bundled real Kepler-10 Q3 (2009) dataset (4,134 observations, normalized PDCSAP flux). The local PostgreSQL option requires the original database and is not required for the hosted demo.

## Run
Python 3.11 recommended.
```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

## Methods
Median, population standard deviation, MAD-based lower threshold, centered rolling median, residual analysis, phase folding and binning. For Kepler-10 b, published period 0.837495 days, epoch 2454964.57375 BJD and duration 1.811 hours are used. With the default phase median window of 97, the difference between average residuals outside and inside the expected transit is approximately 149.39 ppm. Published comparison: 152 ± 4 ppm. No uncertainty estimate or independent period search is performed. Flagged points do not establish a planet discovery.

## Data and references
- MAST: https://archive.stsci.edu/kepler/
- Lightkurve: https://lightkurve.github.io/lightkurve/
- Batalha et al. (2011): https://doi.org/10.1088/0004-637X/729/1/27
- Pandas rolling median: https://pandas.pydata.org/docs/reference/api/pandas.core.window.rolling.Rolling.median.html
- SciPy MAD: https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.median_abs_deviation.html

The optional download script requires Lightkurve (`python -m pip install lightkurve`) and internet access; the bundled data make downloading unnecessary for the app.

## Development
AstroExplorer was developed as a student hackathon project using Python, Pandas, NumPy, Plotly and Streamlit. The development process included database configuration, astronomical data acquisition, mathematical analysis, debugging, testing and web deployment, with AI-assisted coding and technical support.
