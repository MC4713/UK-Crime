# UK Crime Density Animation

This repository builds month-by-month animations of the cumulative number of crimes across UK parliamentary constituencies. Two scripts are provided:

- `Crime-Over-Time.py` – generates a nationwide GIF (`uk_cumulative_crime_kde.gif`) showing every Westminster constituency filling in as cumulative crimes increase.
- `Crime-Over-Time-London.py` – focuses on Greater London (`london_cumulative_crime.gif`), filtering both the crime data and the constituency polygons to the capital.

## Prerequisites

- Python 3.10+
- A virtual environment with the dependencies from `requirements.txt`
- Monthly UK Police street-level CSV downloads organized into `YYYY-MM/` directories in the repo root
- The [`martinjc/UK-GeoJSON`](https://github.com/martinjc/UK-GeoJSON) repository checked out as a submodule (`uk-geojson/`)

## Setup

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# pull the constituency shapes
git submodule update --init --recursive
```

Place the monthly CSV folders (e.g., `2024-08/2024-08-metropolitan-street.csv`) alongside the scripts.

## Usage

Nationwide cumulative GIF:

```bash
venv/bin/python Crime-Over-Time.py
```

Greater London cumulative GIF:

```bash
venv/bin/python Crime-Over-Time-London.py
```

Each script prints progress while iterating through the monthly folders and saves a single animated GIF in the repository root.

## Notes

- The scripts only read the `latitude` and `longitude` columns from the CSVs.
- Colors are normalized across the entire time span so they only brighten as cumulative totals rise.
- Basemap tiles are not downloaded; shading comes from the constituency polygons.
