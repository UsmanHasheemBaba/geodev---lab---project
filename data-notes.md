# Data notes

Project: Health facility access analysis — Bosso LGA, Niger State
GeoDev Lab Africa — Month 1, Week 2

---

## GRID3 BOSSO_LGA_BOUNDARY

- Source: GRID3 (data.grid3.org)
- Feature count: [1 features, polygon] filtered from 774 in the source layer
- Geometry type: [Polygon]

## GRID3 BOSSO_WARD

- Source: GRID3 (data.grid3.org)
- Downloaded: [12-9-2026]
- Feature count: [10 wards in LGA, polygon] filtered out of 5,872 in source layer
- Geometry type: [polygon]
- CRS: [fill in]
- Columns: ward_name (text), lga_name (text), state (text)
- Nulls found: No nulls
- Coverage check: Covers my work area fully

## GRID3 BOSSO_HEALTHCARE_FACILITIES

- Source: GRID3 (data.grid3.org)
- Downloaded: [12-9-2026]
- Feature count: [105 features, point] filtered out of 41778 in source layer
- Geometry type: [Point]
- Columns: ward_name (text), lga_name (text), state (text), facility type (text), facility ownership (text), status (text), longitude (decimal/number), latitude (decimal/number) 
- Nulls found: No nulls
- 
- ## Roads, extracted via bbbike (https://extract.bbbike.org/)
- 
- Query: roads within Bosso LGA
- Extracted: [15-09-2026]
- 17,178 features, lines
- Columns: road_name (text), road_type (text), ref_number (text), 
- Coverage check: Covers my work area fully

---

## Month 3, Week 14 pipeline inputs (Ibadan North LGA, Oyo State)

### data/processed/wards.gpkg (layer: wards)

- Source: course learning pack practice data for Ibadan North [confirm original source]
- Feature count: 12 wards, polygon
- CRS: EPSG:4326 (projected to EPSG:32631 in the pipeline)
- Columns: ward_name (text), lga_name (text), state (text)
- Used for: ward polygons, area, spatial join, nearest distance, elevation zones

### data/raw/health_facilities.csv

- Source: course learning pack practice data for Ibadan North [confirm original source]
- Row count: 41, point coordinates in longitude and latitude (EPSG:4326)
- Columns: name (text), type (text), latitude (decimal), longitude (decimal)
- Notes: type has mixed spellings ("PHC" and "Primary Health Centre"), standardised in the pipeline; no missing coordinates found
- Used for: facility counts per ward and nearest facility distance

### data/raw/ward_population.csv

- Source: course learning pack practice data [confirm original source]
- Row count: 12, one per ward
- Columns: ward (text), population_2024 (integer)
- Notes: names differ from the ward layer (capitals, a trailing space, hyphens), joined on cleaned names
- Used for: population density and facilities per 10,000 people

### data/raw/dem.tif (not in GitHub, listed in .gitignore)

- Source: elevation raster downloaded in Week 12 [fill in the source, for example SRTM or Copernicus DEM]
- Type: single-band raster of elevation in metres
- Used for: mean elevation and elevation range per ward (zonal statistics)
