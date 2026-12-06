# My GeoDev Lab Africa project

Health facility access analysis for Bosso Local Government Area, Niger State.

Built over twelve months with GeoDev Lab Africa, Cohort One.

See `project-brief.md` for the full brief and `data-notes.md` for details on
each dataset used.

## Data

- `BOSSO_LGA_BOUNDARY` — GRID3
- `BOSSO_WARD` — GRID3
- `BOSSO_HEALTHCARE_FACILITIES` — GRID3

## Status

- [x] Week 1 — Project brief written
- [x] Week 2 — Data downloaded, opened, described (in progress)
- [x] Week 3 — Reprojected, clipped, quality-checked
- [x] Week 4 — Spatial analysis run


## Month 2: Development Environment and Early Python

-Week 5: Setup Python, VS Code and the terminal hello.py runs
-Week 6: Set up the project with uv and added pandas. check.py prints the pandas version.  
-Week 7: Analyse.py reads wards.csv, coverts each area and classifies each ward.
-Week 8: inspect_data.py summaries latitude and longitude because they only value data/column in my Bosso health facilities data (boss.csv).
- Week 9: summary.py refactors my inspection into small functions and summarises latitude and longitude in my Bosso health facilities data.

### Month 2 reflection
Writing functions that return values, not just print them, finally clicked for me this month. I am still fuzzy on dictionaries and how `report.items()` loops over them. My capstone shows that 105 of the 114 health facilities in my Bosso data have coordinates, so 9 facilities (mostly hospitals in Minna) are missing locations and cannot be mapped yet.

### Month 3: Geospatial python Automation
-Week 10: Geopandas.Loaded, Checked, joined and mapped my [wards]in code.
- Week 12: Rasters Computed
# Week 13: Batch Processing and Automation

## Overview
This folder contains batch-processing scripts that iterate through LGA facility CSV files, convert valid records into GeoPackages, handle errors gracefully, and record execution details in a summary CSV and log file[span_4](start_span)[span_4](end_span)[span_5](start_span)[span_5](end_span).

## What Broke and What the Log Said
Deliberate Failure (health_facilities copy.csv):During the batch run of 7 files, health_facilities copy.csv failed as expected due to [insert your deliberate error, e.g., missing/corrupted coordinate columns or invalid schema], logging a FAILED status with 0 valid points while allowing the script to continue processing the remaining files[span_6](start_span)[span_6](end_span)[span_7](start_span)[span_7](end_span).
Skipped Existing Files: Five files (akinyele.csv, ibadan_north.csv, ibadan_north_east.csv, ibadan_south_west.csv, and ido.csv) logged WARNING messages (GeoPackage already exists) and were marked as SKIPPED to avoid overwriting existing outputs[span_8](start_span)[span_8](end_span).
Successful Run: egbeda.csv processed cleanly with a SUCCESS status, extracting 15 valid points[span_9](start_span)[span_9](end_span).
Batch Totals: All 7 files completed in 0.770 seconds (1 succeeded, 5 skipped, 1 failed), with full execution details saved to batch_run.log and batch_summary.csv[span_10](start_span)[span_10](end_span).