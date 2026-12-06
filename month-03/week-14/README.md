# Week 14: Pipeline

One command builds population density, facilities per 10,000 people, distance to the nearest facility and mean elevation for the 12 wards of Ibadan North LGA, Oyo State.

## How to run

From the repository root:

```
uv run month-03/week-14/pipeline.py
```

No manual steps. The pipeline reads `data/raw/` and `data/processed/`, and writes everything to `month-03/week-14/outputs/`.

The elevation raster (`data/raw/dem.tif`) is not stored in GitHub because `.tif` files are in `.gitignore`. Keep it on your computer in `data/raw/`. If it is missing, the pipeline still runs, logs a warning, and leaves the elevation columns empty.

## Files

- `ward_tools.py`: helper functions, each with a one-line docstring.
- `pipeline.py`: settings block, five stages (load, clean, analyse, check, save) and `if __name__ == "__main__":`.
- `outputs/ibadan_north_wards.gpkg`: ward indicators and facility points (EPSG:32631).
- `outputs/ward_indicators.csv`: one row per ward with every indicator.
- `outputs/ward_access_map.png`: map with a legend.
- `outputs/findings.md`: findings with numbers, written by the pipeline.
- `outputs/pipeline.log`: what happened in the last run, including check warnings.

See `month-03/README.md` for the question, inputs, findings and limitations.
