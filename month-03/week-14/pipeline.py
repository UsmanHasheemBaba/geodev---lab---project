"""
Week 14 pipeline: health facility access by ward in Ibadan North LGA, Oyo State.

Question: which Ibadan North wards have the fewest health facilities for their
population, the longest distance to the nearest facility, and what is the terrain like?

Run from the repository root:

    uv run month-03/week-14/pipeline.py
"""

import os

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"

import logging
import time
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

from ward_tools import (
    build_findings,
    check,
    count_points_in_polygons,
    flag_underserved,
    join_table_by_name,
    make_map,
    make_points,
    nearest_distance_km,
    rate_per_10k,
    tidy_facility_type,
    update_readme_block,
    zonal_elevation,
)

# ==================================================
# SETTINGS
# ==================================================

ROOT = Path(__file__).resolve().parents[2]  # repository root

WARDS_FILE = ROOT / "data/processed/wards.gpkg"
WARDS_LAYER = "wards"
WARD_NAME_COL = "ward_name"

FACILITIES_CSV = ROOT / "data/raw/health_facilities.csv"
LON_COL, LAT_COL = "longitude", "latitude"

POPULATION_CSV = ROOT / "data/raw/ward_population.csv"
POP_NAME_COL = "ward"
POP_VALUE_COL = "population_2024"

# The first raster that exists is used. Rasters are not stored in GitHub (.gitignore).
RASTER_CANDIDATES = [ROOT / "data/raw/dem.tif", ROOT / "data/raw/dem_ibadan_north.tif"]

INPUT_CRS = "EPSG:4326"
WORKING_CRS = "EPSG:32631"  # UTM zone 31N, metres, covers Ibadan

# Sanity limits used by the checks
MAX_WARD_AREA_KM2 = 50
MAX_DENSITY_PER_KM2 = 50000
MAX_NEAREST_KM = 5
ELEVATION_RANGE_M = (50, 500)

OUT_DIR = ROOT / "month-03/week-14/outputs"
GPKG_FILE = OUT_DIR / "ibadan_north_wards.gpkg"
CSV_FILE = OUT_DIR / "ward_indicators.csv"
MAP_FILE = OUT_DIR / "ward_access_map.png"
FINDINGS_FILE = OUT_DIR / "findings.md"
LOG_FILE = OUT_DIR / "pipeline.log"
MONTH_README = ROOT / "month-03/README.md"


# ==================================================
# LOGGING
# ==================================================

def setup_logging():
    """Send log messages to the console and to outputs/pipeline.log."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        handlers=[logging.FileHandler(LOG_FILE, mode="w", encoding="utf-8"), logging.StreamHandler()],
        force=True,
    )


# ==================================================
# STAGE 1: LOAD
# ==================================================

def stage_1_load():
    """Read the ward polygons, the facility CSV and the population table."""
    logging.info("STAGE 1: load inputs")
    wards = gpd.read_file(WARDS_FILE, layer=WARDS_LAYER)
    table = pd.read_csv(FACILITIES_CSV)
    population = pd.read_csv(POPULATION_CSV)
    raster_path = next((p for p in RASTER_CANDIDATES if p.exists()), None)
    logging.info("Wards: %d polygons, CRS %s", len(wards), wards.crs)
    logging.info("Facilities CSV: %d rows", len(table))
    logging.info("Population table: %d rows", len(population))
    logging.info("Raster: %s", raster_path if raster_path else "NOT FOUND")
    return wards, table, population, raster_path


# ==================================================
# STAGE 2: CLEAN
# ==================================================

def stage_2_clean(wards, table, population):
    """Make points, standardise types, project everything and join population by name."""
    logging.info("STAGE 2: clean and prepare")
    warnings = 0

    rows_before = len(table)
    table = table.dropna(subset=[LON_COL, LAT_COL]).copy()
    dropped = rows_before - len(table)
    warnings += check(dropped == 0, f"{dropped} facility rows dropped for missing coordinates")

    table["type"] = table["type"].apply(tidy_facility_type)
    facilities = make_points(table, LON_COL, LAT_COL, INPUT_CRS).to_crs(WORKING_CRS)
    wards = wards.to_crs(WORKING_CRS)

    wards = join_table_by_name(wards, population, WARD_NAME_COL, POP_NAME_COL, [POP_VALUE_COL])
    unmatched = wards.loc[wards[POP_VALUE_COL].isna(), WARD_NAME_COL].tolist()
    warnings += check(not unmatched, f"wards with no population after name join: {unmatched}")

    logging.info("Facility types: %s", facilities["type"].value_counts().to_dict())
    return wards, facilities, warnings


# ==================================================
# STAGE 3: ANALYSE
# ==================================================

def stage_3_analyse(wards, facilities, raster_path):
    """Add the indicators: area, density, facility count and rate, nearest distance, elevation."""
    logging.info("STAGE 3: analyse")
    wards = wards.copy()

    wards["area_km2"] = (wards.geometry.area / 1_000_000).round(3)
    wards["pop_density_per_km2"] = (wards[POP_VALUE_COL] / wards["area_km2"]).round(0)

    wards["facility_count"] = count_points_in_polygons(wards, facilities, WARD_NAME_COL)
    hospitals = facilities[facilities["type"] == "Hospital"]
    wards["hospital_count"] = count_points_in_polygons(wards, hospitals, WARD_NAME_COL)
    wards["facilities_per_10k"] = rate_per_10k(wards["facility_count"], wards[POP_VALUE_COL])

    wards["nearest_facility_km"] = nearest_distance_km(wards, facilities, WARD_NAME_COL)

    if raster_path is not None:
        elevation = zonal_elevation(raster_path, wards)
        wards = wards.join(elevation)
    else:
        wards["mean_elevation_m"] = np.nan
        wards["elevation_range_m"] = np.nan

    wards["underserved"] = flag_underserved(wards, "facilities_per_10k", "nearest_facility_km")
    logging.info("Indicators added for %d wards", len(wards))
    return wards


# ==================================================
# STAGE 4: CHECK
# ==================================================

def stage_4_check(wards, facilities, raster_path):
    """Run sanity checks on the results and log a warning for anything that looks wrong."""
    logging.info("STAGE 4: check results")
    warnings = 0

    counted = int(wards["facility_count"].sum())
    warnings += check(
        counted == len(facilities),
        f"{counted} of {len(facilities)} facilities counted inside a ward",
    )

    empty = wards.loc[wards["facility_count"] == 0, WARD_NAME_COL].tolist()
    warnings += check(not empty, f"wards with zero facilities: {empty}")

    big = wards.loc[wards["area_km2"] > MAX_WARD_AREA_KM2, WARD_NAME_COL].tolist()
    warnings += check(not big, f"wards larger than {MAX_WARD_AREA_KM2} km2 (check CRS): {big}")

    dense = wards.loc[wards["pop_density_per_km2"] > MAX_DENSITY_PER_KM2, WARD_NAME_COL].tolist()
    warnings += check(not dense, f"wards denser than {MAX_DENSITY_PER_KM2} people per km2: {dense}")

    far = wards.loc[wards["nearest_facility_km"] > MAX_NEAREST_KM, WARD_NAME_COL].tolist()
    warnings += check(not far, f"wards more than {MAX_NEAREST_KM} km from a facility: {far}")

    if raster_path is None:
        warnings += check(False, "no raster found, elevation indicators are empty")
    else:
        elev = wards["mean_elevation_m"]
        missing = int(elev.isna().sum())
        warnings += check(missing == 0, f"{missing} wards have no elevation value")
        low, high = ELEVATION_RANGE_M
        odd = wards.loc[(elev < low) | (elev > high), WARD_NAME_COL].tolist()
        warnings += check(not odd, f"mean elevation outside {low}-{high} m: {odd}")

    logging.info("Checks finished with %d warning(s)", warnings)
    return warnings


# ==================================================
# STAGE 5: SAVE
# ==================================================

def stage_5_save(wards, facilities):
    """Write the GeoPackage, CSV, map PNG and findings, and fill the month README block."""
    logging.info("STAGE 5: save outputs")
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    if GPKG_FILE.exists():
        GPKG_FILE.unlink()
    wards.drop(columns=["join_key"]).to_file(GPKG_FILE, layer="ward_indicators", driver="GPKG")
    facilities.to_file(GPKG_FILE, layer="facilities", driver="GPKG")

    columns = [
        WARD_NAME_COL, POP_VALUE_COL, "area_km2", "pop_density_per_km2", "facility_count",
        "hospital_count", "facilities_per_10k", "nearest_facility_km",
        "mean_elevation_m", "elevation_range_m", "underserved",
    ]
    wards[columns].to_csv(CSV_FILE, index=False)

    make_map(
        wards, facilities, "facilities_per_10k", MAP_FILE,
        "Health facility access by ward, Ibadan North LGA",
    )

    findings = build_findings(wards)
    FINDINGS_FILE.write_text(findings + "\n", encoding="utf-8")
    if update_readme_block(MONTH_README, findings):
        logging.info("Findings written into %s", MONTH_README)

    for path in (GPKG_FILE, CSV_FILE, MAP_FILE, FINDINGS_FILE):
        logging.info("Saved %s", path.relative_to(ROOT))


# ==================================================
# MAIN
# ==================================================

def main():
    """Run the five stages in order and report the total time and warning count."""
    start = time.perf_counter()
    setup_logging()
    logging.info("PIPELINE STARTED")

    wards, table, population, raster_path = stage_1_load()
    wards, facilities, warnings = stage_2_clean(wards, table, population)
    wards = stage_3_analyse(wards, facilities, raster_path)
    warnings += stage_4_check(wards, facilities, raster_path)
    stage_5_save(wards, facilities)

    logging.info("PIPELINE FINISHED in %.1f s with %d warning(s)", time.perf_counter() - start, warnings)


if __name__ == "__main__":
    main()
