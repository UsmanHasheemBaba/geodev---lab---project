# Month 3: Geospatial Python automation

## Question

Which wards in Ibadan North LGA (Oyo State) have the fewest health facilities for their population, the longest distance to the nearest facility, and what is the terrain like in each ward?

## What the pipeline does

`month-03/week-14/pipeline.py` runs five stages in one go:

1. **Load**: reads the ward polygons, the facility coordinate CSV, the ward population table and the elevation raster.
2. **Clean**: drops facilities with no coordinates, standardises facility types ("PHC" and "Primary Health Centre" become one type), projects everything to UTM 31N (EPSG:32631), and joins population to wards by cleaned name.
3. **Analyse**: adds eight indicators per ward: area, population density, facility count (spatial join), hospital count, facilities per 10,000 people, distance from the ward centroid to the nearest facility (nearest-neighbour join), mean elevation and elevation range (raster), plus an "underserved" flag.
4. **Check**: logs a warning when something looks wrong (unmatched names, facilities outside every ward, wards with no facility, implausible area, density, distance or elevation, missing raster).
5. **Save**: writes the GeoPackage, CSV, map and log.

## How to run

From the repository root:

```
uv run month-03/week-14/pipeline.py
```

## Inputs

| Input | Type | File |
| --- | --- | --- |
| Ward boundaries (12 wards) | polygon layer | `data/processed/wards.gpkg` |
| Health facilities (41) | coordinate CSV | `data/raw/health_facilities.csv` |
| Ward population 2024 | table, joined by ward name | `data/raw/ward_population.csv` |
| Elevation (DEM) | raster, kept on my computer | `data/raw/dem.tif` |

Sources and details are in `data-notes.md`.

## Outputs

All in `month-03/week-14/outputs/`: `ibadan_north_wards.gpkg`, `ward_indicators.csv`, `ward_access_map.png`, `findings.md` and `pipeline.log`.

## Findings

The numbers below are written automatically by the pipeline each time it runs.

<!-- FINDINGS:START -->
- Wards analysed: 12. Total population (2024): 385,800. Total area: 58.6 km2. Facilities counted inside wards: 41.
- Lowest facility rate: Oke-Are with 0.0 facilities per 10,000 people (0 facilities, population 24,300).
- Highest facility rate: Oke-Aremo with 3.57 per 10,000 people.
- Furthest ward centre from a facility: Agbowo at 3.87 km (median across wards: 0.45 km).
- Wards with no facility inside them: 5 (Oke-Are, Basorun, Ashi, Samonda, Agbowo).
- Underserved wards (below-median facility rate and above-median distance): 6 (Inalende, Oke-Are, Basorun, Ashi, Samonda, Agbowo).
- Most densely populated ward: Agbowo at 10,715 people per km2.
- Mean ward elevation runs from 164.5 m (Samonda) to 273.9 m (Sabo). Correlation between elevation and distance to nearest facility: -0.61 (only 12 wards, so treat it as a hint).
<!-- FINDINGS:END -->

## Limitations

- Distance is straight-line from the ward centroid, not travel time along roads, so it can understate real journeys.
- A ward centroid is one point, so it hides differences inside a large ward.
- All facility types count the same: a dispensary and a hospital each add one to the count. Hospitals are also counted separately.
- Population is a single 2024 figure per ward from a table, and the ward join depends on names matching after cleaning.
- With only 12 wards, any correlation (for example elevation against distance) is a hint, not evidence.
- The "underserved" flag uses medians of these 12 wards, so it ranks wards against each other, not against a national standard.
- Elevation comes from a DEM that is not stored in GitHub, so a fresh clone needs the raster added before elevation is filled in.

## Weeks

- [Week 10: Geopandas, load, join and map](../month-3/week-10/)
- [Week 11: Spatial operations, CRS and nearest distance](../month-3/week-11/)
- [Week 12: Rasters, NDVI and zonal statistics](../month-3/week-12/)
- [Week 13: Batch processing with logging](../month-3/week-13/)
- [Week 14: The pipeline](week-14/)
