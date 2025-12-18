# ============================================
# LONDON CUMULATIVE CRIME PER CONSTITUENCY → GIF
# ============================================

import pandas as pd
import geopandas as gpd
import numpy as np
import matplotlib.pyplot as plt
from matplotlib import colors
from pathlib import Path
from io import BytesIO
from PIL import Image
from shapely.geometry import box

# ---------- CONFIG ----------
BASE_DIR = Path.cwd()
OUT_GIF = "london_cumulative_crime.gif"

# Paths
CONSTITUENCY_FILES = [
    BASE_DIR / "uk-geojson" / "json" / "electoral" / "gb" / "wpc.json",
]

LON_MIN, LAT_MIN = -0.563, 51.261
LON_MAX, LAT_MAX = 0.300, 51.700
LONDON_BOUNDS = box(LON_MIN, LAT_MIN, LON_MAX, LAT_MAX)

FRAME_DURATION = 500               # ms
COLORMAP = "plasma"
COLOR_GAMMA = 0.6                  # < 1 brightens lower counts
EDGE_COLOR = "#2d2d2d"
FIG_BG = "#f4f4f4"
# ----------------------------

# Helpers
def is_month_dir(path: Path) -> bool:
    name = path.name
    return (
        path.is_dir()
        and len(name) == 7
        and name[4] == "-"
        and name[:4].isdigit()
        and name[5:].isdigit()
    )

# Data loaders
def load_constituencies():
    """Load Westminster constituency polygons clipped to Greater London."""
    gdfs = []
    name_fields = [
        "PCON24NM",
        "PCON23NM",
        "PCON22NM",
        "PCON17NM",
        "PCON15NM",
        "PCON13NM",
        "name",
    ]

    for path in CONSTITUENCY_FILES:
        if not path.exists():
            continue
        gdf = gpd.read_file(path)
        gdf = gdf.to_crs(4326)
        gdf = gdf[gdf.intersects(LONDON_BOUNDS)]
        if gdf.empty:
            continue
        for field in name_fields:
            if field in gdf.columns:
                gdf = gdf.rename(columns={field: "name"})
                break
        if "name" not in gdf.columns:
            gdf["name"] = "Unknown"
        gdfs.append(gdf[["name", "geometry"]])

    if not gdfs:
        raise FileNotFoundError(
            "No constituency GeoJSON files found. "
            "Make sure the uk-geojson repository is available."
        )

    constituencies = pd.concat(gdfs, ignore_index=True)
    constituencies = constituencies.to_crs(3857).reset_index(drop=True)
    return constituencies

def load_month_points(month_dir):
    dfs = []

    for csv in sorted(month_dir.glob("*-street.csv")):
        df = pd.read_csv(
            csv,
            usecols=lambda col: col.lower() in {"latitude", "longitude"},
            low_memory=False,
        )
        df.columns = [col.lower() for col in df.columns]
        df = df.dropna(subset=["latitude", "longitude"])
        df = df[
            df.longitude.between(LON_MIN, LON_MAX)
            & df.latitude.between(LAT_MIN, LAT_MAX)
        ]
        if not df.empty:
            dfs.append(df)

    if not dfs:
        return None

    df = pd.concat(dfs, ignore_index=True)

    gdf = gpd.GeoDataFrame(
        df,
        geometry=gpd.points_from_xy(df.longitude, df.latitude),
        crs="EPSG:4326"
    ).to_crs(3857)

    return gdf

def count_crimes_per_constituency(gdf, constituencies):
    """Return per-constituency counts for the supplied month."""
    if gdf is None or gdf.empty:
        return np.zeros(len(constituencies), dtype=float), 0

    joined = gpd.sjoin(
        gdf,
        constituencies,
        how="left",
        predicate="within"
    )

    counts = joined.groupby("index_right").size()
    if counts.empty:
        return np.zeros(len(constituencies), dtype=float), 0

    per_constituency = np.zeros(len(constituencies), dtype=float)
    per_constituency[counts.index.to_numpy(dtype=int)] = counts.to_numpy()
    return per_constituency, int(counts.sum())


def plot_frame(constituencies, values, month, vmax, total_crimes):
    fig, ax = plt.subplots(figsize=(6, 9))
    fig.patch.set_facecolor(FIG_BG)
    ax.set_facecolor(FIG_BG)

    norm_max = max(vmax, 1)
    data = constituencies.copy()
    data["value"] = values
    norm = colors.PowerNorm(gamma=COLOR_GAMMA, vmin=0, vmax=norm_max)

    data.plot(
        column="value",
        cmap=COLORMAP,
        linewidth=0.2,
        edgecolor=EDGE_COLOR,
        ax=ax,
        norm=norm,
        missing_kwds={"color": "#d9d9d9", "edgecolor": EDGE_COLOR}
    )

    ax.set_title(f"Greater London cumulative crimes per constituency – {month}", fontsize=12)
    ax.axis("off")

    sm = plt.cm.ScalarMappable(cmap=COLORMAP, norm=norm)
    sm._A = []
    cbar = fig.colorbar(sm, ax=ax, fraction=0.035, pad=0.01)
    cbar.set_label("Cumulative crimes", fontsize=9)

    ax.text(
        0.02,
        0.92,
        month,
        transform=ax.transAxes,
        fontsize=14,
        fontweight="bold",
        color="#111",
        bbox=dict(facecolor="white", alpha=0.8, edgecolor="none", boxstyle="round,pad=0.3"),
    )
    ax.text(
        0.02,
        0.06,
        f"Total crimes: {total_crimes:,}",
        transform=ax.transAxes,
        fontsize=11,
        color="#111",
        bbox=dict(facecolor="white", alpha=0.85, edgecolor="none", boxstyle="round,pad=0.25"),
    )

    plt.tight_layout()
    with BytesIO() as buffer:
        fig.savefig(buffer, dpi=150, format="png")
        plt.close(fig)
        buffer.seek(0)
        image = Image.open(buffer).convert("RGBA")
    return image

# ---------- MAIN ----------
month_dirs = sorted(d for d in BASE_DIR.iterdir() if is_month_dir(d))

if not month_dirs:
    raise SystemExit("No YYYY-MM directories found in the working directory.")

constituencies = load_constituencies()
cum_counts = np.zeros(len(constituencies), dtype=float)
total_crimes = 0
snapshots = []

for month_dir in month_dirs:
    month = month_dir.name
    print("Processing", month)

    gdf = load_month_points(month_dir)
    if gdf is None:
        print(f"  No usable latitude/longitude values found in {month_dir.name}; skipping counts.")
        month_counts = np.zeros(len(constituencies), dtype=float)
        month_total = 0
    else:
        month_counts, month_total = count_crimes_per_constituency(gdf, constituencies)

    cum_counts += month_counts
    total_crimes += month_total
    snapshots.append((month, cum_counts.copy(), total_crimes))

if not snapshots:
    raise SystemExit("No frames produced.")

vmax = max(1, max(counts.max() for _, counts, _ in snapshots))

frames = [
    plot_frame(constituencies, counts, month, vmax, total)
    for month, counts, total in snapshots
]

# Build GIF
frames[0].save(
    OUT_GIF,
    save_all=True,
    append_images=frames[1:],
    duration=FRAME_DURATION,
    loop=0
)

print("Saved:", OUT_GIF)
