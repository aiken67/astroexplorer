"""Download a real Kepler-10 light curve for AstroExplorer, without changing PostgreSQL."""
from pathlib import Path
import numpy as np
import pandas as pd
import lightkurve as lk

target = "Kepler-10"
result = lk.search_lightcurve(target, mission="Kepler", author="Kepler", quarter=3, exptime=1800)
if len(result) == 0:
    raise RuntimeError("No matching Kepler observations found.")
print(result)
lc = result.download(quality_bitmask="default")
if lc is None:
    raise RuntimeError("Download failed.")
lc = lc.remove_nans().normalize()
time_bjd = np.asarray(lc.time.tdb.jd, dtype=float)
flux = np.asarray(lc.flux.value, dtype=float)
df = pd.DataFrame({"time_bjd_tdb": time_bjd, "flux": flux})
df = df.replace([np.inf, -np.inf], np.nan).dropna().sort_values("time_bjd_tdb")
if df.empty:
    raise RuntimeError("No valid observations.")
df["day"] = df["time_bjd_tdb"] - df["time_bjd_tdb"].iloc[0]
df["star_id"] = "Kepler-10"
df["name"] = "Kepler-10 (Kepler Q3, real data)"
df["source"] = "MAST / Kepler Q3 / Lightkurve / PDCSAP normalized"
path = Path(__file__).resolve().parent / "data" / "kepler10_real.csv"
path.parent.mkdir(exist_ok=True)
df[["day", "flux", "star_id", "name", "time_bjd_tdb", "source"]].to_csv(path, index=False)
print(f"Saved {len(df)} observations to {path}")
