
"""
BATCH CSV CLEANER AND GEOPACKAGE CONVERTER

Features:
1. Cleans all CSV files in the input folder.
2. Standardizes column names.
3. Removes empty rows and duplicate records.
4. Identifies latitude and longitude columns.
5. Validates existing coordinates without inventing new ones.
6. Preserves records with missing/invalid coordinates in cleaned CSVs.
7. Converts valid coordinates into GeoPackage points.
8. Generates batch_summary.csv.
9. Generates batch_run.log.
10. Displays individual and total processing times.

Run from the root of your repository:

    uv run month-3/week-13/batch_convert.py
"""

# ==================================================
# 1. MEMORY SETTINGS
# ==================================================

import os

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"


# ==================================================
# 2. IMPORTS
# ==================================================

import logging
import re
import time

from datetime import datetime
from pathlib import Path

import geopandas as gpd
import pandas as pd


# ==================================================
# 3. SETTINGS
# ==================================================

INPUT_FOLDER = Path("data/raw/lga_facilities")

CLEANED_FOLDER = Path("data/cleaned/lga_facilities")

OUTPUT_FOLDER = Path("data/processed/lga_points")

SUMMARY_FILE = Path("month-3/week-13/batch_summary.csv")

LOG_FILE = Path("month-3/week-13/batch_run.log")

WORKING_CRS = "EPSG:32631"

OVERWRITE = False


# ==================================================
# 4. LOGGING CONFIGURATION
# ==================================================

def setup_logging():

    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        handlers=[
            logging.FileHandler(
                LOG_FILE,
                mode="w",
                encoding="utf-8"
            ),
            logging.StreamHandler()
        ],
        force=True
    )


# ==================================================
# 5. STANDARDIZE COLUMN NAMES
# ==================================================

def standardize_column_names(df):

    new_columns = []

    for column in df.columns:

        column = str(column).strip().lower()

        column = re.sub(r"[^a-z0-9]+", "_", column)

        column = column.strip("_")

        new_columns.append(column)

    # Avoid silently overwriting columns with duplicate names
    if len(new_columns) != len(set(new_columns)):
        raise ValueError(
            "Duplicate column names detected after standardization"
        )

    df.columns = new_columns

    return df


# ==================================================
# 6. IDENTIFY COORDINATE COLUMNS
# ==================================================

def identify_coordinates(df):

    latitude_names = [
        "latitude",
        "lat",
        "y_coordinate",
        "y_coord"
    ]

    longitude_names = [
        "longitude",
        "lon",
        "lng",
        "long",
        "x_coordinate",
        "x_coord"
    ]

    latitude = next(
        (name for name in latitude_names if name in df.columns),
        None
    )

    longitude = next(
        (name for name in longitude_names if name in df.columns),
        None
    )

    if latitude is None or longitude is None:

        raise ValueError(
            "Latitude or longitude column not found. "
            "Expected columns such as latitude/longitude or lat/lon."
        )

    # Standardize coordinate names
    if latitude != "latitude":
        df.rename(columns={latitude: "latitude"}, inplace=True)

    if longitude != "longitude":
        df.rename(columns={longitude: "longitude"}, inplace=True)

    return df


# ==================================================
# 7. CLEAN AND VALIDATE CSV
# ==================================================

def clean_csv(csv_path):

    logging.info(f"Reading CSV: {csv_path.name}")

    df = pd.read_csv(csv_path)

    original_rows = len(df)

    # Standardize column names
    df = standardize_column_names(df)

    # Remove completely empty rows
    df = df.dropna(how="all")

    empty_rows_removed = original_rows - len(df)

    # Remove duplicate records
    before_duplicates = len(df)

    df = df.drop_duplicates()

    duplicates_removed = before_duplicates - len(df)

    # Identify coordinate columns
    df = identify_coordinates(df)

    # Preserve original coordinate values for reporting
    original_latitude = df["latitude"].copy()
    original_longitude = df["longitude"].copy()

    # Convert coordinate columns to numeric
    df["latitude"] = pd.to_numeric(
        df["latitude"],
        errors="coerce"
    )

    df["longitude"] = pd.to_numeric(
        df["longitude"],
        errors="coerce"
    )

    # Identify missing coordinates
    missing_mask = (
        original_latitude.isna()
        | original_longitude.isna()
        | original_latitude.astype(str).str.strip().eq("")
        | original_longitude.astype(str).str.strip().eq("")
    )

    # Identify invalid coordinates
    invalid_numeric = (
        df["latitude"].isna()
        | df["longitude"].isna()
    ) & ~missing_mask

    invalid_range = (
        ~df["latitude"].between(-90, 90)
        | ~df["longitude"].between(-180, 180)
    ) & ~missing_mask & ~invalid_numeric

    invalid_mask = invalid_numeric | invalid_range

    # Valid coordinates
    valid_mask = (
        df["latitude"].between(-90, 90)
        & df["longitude"].between(-180, 180)
        & ~missing_mask
    )

    missing_coordinates = int(missing_mask.sum())

    invalid_coordinates = int(invalid_mask.sum())

    valid_points = int(valid_mask.sum())

    # Add coordinate validation status
    df["coordinate_status"] = "VALID"

    df.loc[
        missing_mask,
        "coordinate_status"
    ] = "MISSING_COORDINATES"

    df.loc[
        invalid_numeric,
        "coordinate_status"
    ] = "INVALID_COORDINATES"

    df.loc[
        invalid_range,
        "coordinate_status"
    ] = "OUT_OF_RANGE"

    # Save cleaned CSV
    CLEANED_FOLDER.mkdir(
        parents=True,
        exist_ok=True
    )

    cleaned_path = CLEANED_FOLDER / f"{csv_path.stem}_cleaned.csv"

    df.to_csv(
        cleaned_path,
        index=False
    )

    logging.info(
        f"Cleaned CSV saved: {cleaned_path}"
    )

    return {
        "data": df,
        "original_rows": original_rows,
        "empty_rows_removed": empty_rows_removed,
        "duplicates_removed": duplicates_removed,
        "missing_coordinates": missing_coordinates,
        "invalid_coordinates": invalid_coordinates,
        "valid_mask": valid_mask,
        "cleaned_file": str(cleaned_path)
    }


# ==================================================
# 8. CONVERT VALID RECORDS TO POINTS
# ==================================================

def convert_to_geopackage(df, csv_path, valid_mask):

    valid_df = df.loc[valid_mask].copy()

    if valid_df.empty:

        logging.warning(
            f"No valid coordinates available for {csv_path.name}"
        )

        return None, 0

    points = gpd.GeoDataFrame(
        valid_df,
        geometry=gpd.points_from_xy(
            valid_df["longitude"],
            valid_df["latitude"]
        ),
        crs="EPSG:4326"
    )

    points = points.to_crs(WORKING_CRS)

    OUTPUT_FOLDER.mkdir(
        parents=True,
        exist_ok=True
    )

    output_path = OUTPUT_FOLDER / f"{csv_path.stem}.gpkg"

    points.to_file(
        output_path,
        layer="facilities",
        driver="GPKG"
    )

    logging.info(
        f"GeoPackage created: {output_path}"
    )

    return str(output_path), len(points)


# ==================================================
# 9. PROCESS ONE CSV
# ==================================================

def process_one(csv_path):

    start = time.perf_counter()

    start_datetime = datetime.now().astimezone().isoformat(
        timespec="seconds"
    )

    result = {
        "filename": csv_path.name,
        "status": "FAILED",
        "original_rows": 0,
        "empty_rows_removed": 0,
        "duplicates_removed": 0,
        "missing_coordinates": 0,
        "invalid_coordinates": 0,
        "valid_points": 0,
        "cleaned_file": "",
        "output_file": "",
        "start_time": start_datetime,
        "end_time": "",
        "processing_seconds": 0,
        "error": ""
    }

    logging.info(f"STARTING FILE: {csv_path.name}")

    try:

        # Check existing output
        output_path = OUTPUT_FOLDER / f"{csv_path.stem}.gpkg"

        if output_path.exists() and not OVERWRITE:

            result["status"] = "SKIPPED"

            logging.warning(
                f"Skipped {csv_path.name}: GeoPackage already exists"
            )

            return result

        # Clean CSV
        cleaned = clean_csv(csv_path)

        result["original_rows"] = cleaned["original_rows"]

        result["empty_rows_removed"] = cleaned["empty_rows_removed"]

        result["duplicates_removed"] = cleaned["duplicates_removed"]

        result["missing_coordinates"] = cleaned["missing_coordinates"]

        result["invalid_coordinates"] = cleaned["invalid_coordinates"]

        result["cleaned_file"] = cleaned["cleaned_file"]

        # Convert valid coordinates
        output_file, point_count = convert_to_geopackage(
            cleaned["data"],
            csv_path,
            cleaned["valid_mask"]
        )

        result["valid_points"] = point_count

        result["output_file"] = output_file or ""

        result["status"] = "SUCCESS"

        logging.info(
            f"SUCCESS: {csv_path.name} | "
            f"Points: {point_count}"
        )

    except Exception as error:

        result["status"] = "FAILED"

        result["error"] = str(error)

        logging.exception(
            f"FAILED: {csv_path.name}"
        )

    finally:

        result["end_time"] = datetime.now().astimezone().isoformat(
            timespec="seconds"
        )

        result["processing_seconds"] = round(
            time.perf_counter() - start,
            3
        )

        logging.info(
            f"FINISHED: {csv_path.name} | "
            f"Status: {result['status']} | "
            f"Time: {result['processing_seconds']} seconds"
        )

    return result


# ==================================================
# 10. GENERATE BATCH SUMMARY
# ==================================================

def generate_summary(results):

    SUMMARY_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    summary = pd.DataFrame(results)

    summary.to_csv(
        SUMMARY_FILE,
        index=False
    )

    logging.info(
        f"Batch summary saved: {SUMMARY_FILE}"
    )


# ==================================================
# 11. DISPLAY BATCH RUN LOG VIEW
# ==================================================

def display_batch_view(results, total_time):

    successful = sum(
        r["status"] == "SUCCESS" for r in results
    )

    skipped = sum(
        r["status"] == "SKIPPED" for r in results
    )

    failed = sum(
        r["status"] == "FAILED" for r in results
    )

    total_points = sum(
        r["valid_points"] for r in results
    )

    print("\n" + "=" * 90)

    print("                 FACILITY CSV BATCH PROCESSING REPORT")

    print("=" * 90)

    print(f"Total files processed : {len(results)}")
    print(f"Successful            : {successful}")
    print(f"Skipped               : {skipped}")
    print(f"Failed                : {failed}")
    print(f"Total valid points    : {total_points}")

    print("-" * 90)

    print(
        f"{'FILENAME':<25}"
        f"{'STATUS':<12}"
        f"{'POINTS':<10}"
        f"{'TIME (SEC)':<12}"
    )

    print("-" * 90)

    for r in results:

        print(
            f"{r['filename'][:24]:<25}"
            f"{r['status']:<12}"
            f"{r['valid_points']:<10}"
            f"{r['processing_seconds']:<12}"
        )

    print("-" * 90)

    print(f"TOTAL BATCH TIME: {total_time:.3f} seconds")

    print(f"SUMMARY CSV: {SUMMARY_FILE}")

    print(f"LOG FILE: {LOG_FILE}")

    print("=" * 90)


# ==================================================
# 12. MAIN FUNCTION
# ==================================================

def main():

    setup_logging()

    OUTPUT_FOLDER.mkdir(
        parents=True,
        exist_ok=True
    )

    CLEANED_FOLDER.mkdir(
        parents=True,
        exist_ok=True
    )

    if not INPUT_FOLDER.exists():

        logging.error(
            f"Input folder does not exist: {INPUT_FOLDER}"
        )

        return

    csv_files = sorted(
        INPUT_FOLDER.glob("*.csv")
    )

    results = []

    batch_start = time.perf_counter()

    logging.info("=" * 60)
    logging.info("BATCH PROCESSING STARTED")
    logging.info(f"Files discovered: {len(csv_files)}")
    logging.info("=" * 60)

    for number, csv_path in enumerate(csv_files, start=1):

        logging.info(
            f"FILE {number} OF {len(csv_files)}"
        )

        result = process_one(csv_path)

        results.append(result)

    total_time = time.perf_counter() - batch_start

    # Generate summary report
    generate_summary(results)

    # Display results
    display_batch_view(
        results,
        total_time
    )

    logging.info("=" * 60)
    logging.info("BATCH PROCESSING COMPLETED")
    logging.info(f"Total processing time: {total_time:.3f} seconds")
    logging.info("=" * 60)


# ==================================================
# 13. ENTRY POINT
# ==================================================

if __name__ == "__main__":

    main()
