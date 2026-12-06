"""Reusable helper functions for the Week 14 Ibadan North ward pipeline."""

import logging
from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")  # draw to a file, no window needed

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
from matplotlib.lines import Line2D
from rasterio.mask import mask

FINDINGS_START = "<!-- FINDINGS:START -->"
FINDINGS_END = "<!-- FINDINGS:END -->"


def clean_name(name):
    """Return a name stripped, upper-cased and with hyphens turned into spaces."""
    return " ".join(str(name).replace("-", " ").upper().split())


def tidy_facility_type(value):
    """Return one standard facility type, so 'PHC' and 'Primary Health Centre' match."""
    text = str(value).strip()
    return "Primary Health Centre" if text.upper() == "PHC" else text


def make_points(table, lon_col, lat_col, crs="EPSG:4326"):
    """Turn a table with coordinate columns into a GeoDataFrame of points."""
    return gpd.GeoDataFrame(
        table,
        geometry=gpd.points_from_xy(table[lon_col], table[lat_col]),
        crs=crs,
    )


def join_table_by_name(polygons, table, polygon_col, table_col, keep_cols):
    """Join a table onto polygons using cleaned names, keeping only keep_cols."""
    polygons = polygons.copy()
    table = table.copy()
    polygons["join_key"] = polygons[polygon_col].apply(clean_name)
    table["join_key"] = table[table_col].apply(clean_name)
    table = table.drop_duplicates("join_key")
    return polygons.merge(table[["join_key"] + keep_cols], on="join_key", how="left")


def count_points_in_polygons(polygons, points, id_col):
    """Count how many points fall inside each polygon, using a spatial join."""
    joined = gpd.sjoin(
        points, polygons[[id_col, "geometry"]], how="inner", predicate="within"
    )
    counts = joined.groupby(id_col).size()
    return polygons[id_col].map(counts).fillna(0).astype(int)


def nearest_distance_km(polygons, points, id_col):
    """Return the distance in km from each polygon centroid to its nearest point."""
    centres = gpd.GeoDataFrame(
        {id_col: polygons[id_col]},
        geometry=polygons.geometry.centroid,
        crs=polygons.crs,
    )
    nearest = gpd.sjoin_nearest(
        centres, points[["geometry"]], how="left", distance_col="distance_m"
    )
    km = nearest.groupby(id_col)["distance_m"].min() / 1000
    return polygons[id_col].map(km).round(2)


def zonal_elevation(raster_path, polygons):
    """Return mean and range of raster values inside each polygon as a DataFrame."""
    means, ranges = [], []
    with rasterio.open(raster_path) as src:
        zones = polygons.to_crs(src.crs)
        for geom in zones.geometry:
            try:
                cells, _ = mask(src, [geom], crop=True, filled=False)
                values = cells.compressed().astype("float64")
                values = values[np.isfinite(values)]
            except ValueError:  # polygon does not overlap the raster
                values = np.array([])
            if values.size == 0:
                means.append(np.nan)
                ranges.append(np.nan)
            else:
                means.append(values.mean())
                ranges.append(values.max() - values.min())
    return pd.DataFrame(
        {
            "mean_elevation_m": np.round(means, 1),
            "elevation_range_m": np.round(ranges, 1),
        },
        index=polygons.index,
    )


def rate_per_10k(count, population):
    """Return count per 10,000 people, or NaN where population is missing or zero."""
    safe_pop = population.where(population > 0)
    return (count / safe_pop * 10000).round(2)


def flag_underserved(df, rate_col, distance_col):
    """Flag rows with a below-median facility rate and above-median distance."""
    low_rate = df[rate_col] < df[rate_col].median()
    far_away = df[distance_col] > df[distance_col].median()
    return low_rate & far_away


def check(ok, message):
    """Log a warning with message when ok is False, and return 1 if it warned else 0."""
    if ok:
        logging.info("CHECK PASSED: %s", message)
        return 0
    logging.warning("CHECK FAILED: %s", message)
    return 1


def make_map(wards, facilities, column, out_path, title):
    """Draw a ward choropleth with facility points and a legend, saved as a PNG."""
    fig, ax = plt.subplots(figsize=(9, 9))
    wards.plot(
        column=column,
        cmap="YlGnBu",
        edgecolor="white",
        linewidth=0.8,
        legend=True,
        legend_kwds={"label": "Facilities per 10,000 people", "shrink": 0.55},
        missing_kwds={"color": "lightgrey"},
        ax=ax,
    )
    handles = []
    if wards["underserved"].any():
        wards[wards["underserved"]].boundary.plot(ax=ax, color="crimson", linewidth=2.5)
        handles.append(Line2D([0], [0], color="crimson", lw=2.5, label="Underserved ward"))

    palette = plt.get_cmap("tab10")
    for i, ftype in enumerate(sorted(facilities["type"].unique())):
        subset = facilities[facilities["type"] == ftype]
        subset.plot(ax=ax, color=palette(i), markersize=30, edgecolor="black", linewidth=0.4)
        handles.append(
            Line2D([0], [0], marker="o", color="none", markerfacecolor=palette(i),
                   markeredgecolor="black", markersize=7, label=ftype)
        )

    for _, row in wards.iterrows():
        point = row.geometry.representative_point()
        ax.annotate(row["ward_name"], (point.x, point.y), ha="center", fontsize=7)

    ax.legend(handles=handles, title="Facility type", loc="lower left", fontsize=8)
    ax.set_title(title)
    ax.set_xlabel("Easting (m, UTM 31N)")
    ax.set_ylabel("Northing (m, UTM 31N)")
    fig.text(0.01, 0.01, "Data: ward boundaries, facility CSV, ward population CSV (2024).", fontsize=7)
    fig.tight_layout()
    fig.savefig(out_path, dpi=200)
    plt.close(fig)


def _extreme(df, col, largest):
    """Return the row with the largest or smallest value in col, or None if all missing."""
    if df[col].notna().sum() == 0:
        return None
    idx = df[col].idxmax() if largest else df[col].idxmin()
    return df.loc[idx]


def build_findings(w):
    """Build a markdown list of numeric findings from the ward indicator table."""
    lines = [
        f"- Wards analysed: {len(w)}. Total population (2024): {int(w['population_2024'].sum()):,}. "
        f"Total area: {w['area_km2'].sum():.1f} km2. "
        f"Facilities counted inside wards: {int(w['facility_count'].sum())}."
    ]
    row = _extreme(w, "facilities_per_10k", largest=False)
    if row is not None:
        lines.append(
            f"- Lowest facility rate: {row['ward_name']} with {row['facilities_per_10k']} "
            f"facilities per 10,000 people ({int(row['facility_count'])} facilities, "
            f"population {int(row['population_2024']):,})."
        )
    row = _extreme(w, "facilities_per_10k", largest=True)
    if row is not None:
        lines.append(
            f"- Highest facility rate: {row['ward_name']} with {row['facilities_per_10k']} per 10,000 people."
        )
    row = _extreme(w, "nearest_facility_km", largest=True)
    if row is not None:
        lines.append(
            f"- Furthest ward centre from a facility: {row['ward_name']} at "
            f"{row['nearest_facility_km']} km (median across wards: {w['nearest_facility_km'].median():.2f} km)."
        )
    empty = w.loc[w["facility_count"] == 0, "ward_name"].tolist()
    lines.append(
        f"- Wards with no facility inside them: {len(empty)}"
        + (f" ({', '.join(empty)})." if empty else ".")
    )
    under = w.loc[w["underserved"], "ward_name"].tolist()
    lines.append(
        f"- Underserved wards (below-median facility rate and above-median distance): "
        f"{len(under)}" + (f" ({', '.join(under)})." if under else ".")
    )
    dens = _extreme(w, "pop_density_per_km2", largest=True)
    if dens is not None:
        lines.append(
            f"- Most densely populated ward: {dens['ward_name']} at {int(dens['pop_density_per_km2']):,} people per km2."
        )
    if w["mean_elevation_m"].notna().sum() >= 3:
        lo = _extreme(w, "mean_elevation_m", largest=False)
        hi = _extreme(w, "mean_elevation_m", largest=True)
        corr = w["mean_elevation_m"].corr(w["nearest_facility_km"])
        lines.append(
            f"- Mean ward elevation runs from {lo['mean_elevation_m']} m ({lo['ward_name']}) to "
            f"{hi['mean_elevation_m']} m ({hi['ward_name']}). Correlation between elevation and "
            f"distance to nearest facility: {corr:.2f} (only {len(w)} wards, so treat it as a hint)."
        )
    else:
        lines.append("- Elevation was not available in this run, so no elevation finding.")
    return "\n".join(lines)


def update_readme_block(path, text):
    """Replace the text between the FINDINGS markers in a README, returning True if done."""
    path = Path(path)
    if not path.exists():
        logging.warning("README not found, findings not written: %s", path)
        return False
    content = path.read_text(encoding="utf-8")
    if FINDINGS_START not in content or FINDINGS_END not in content:
        logging.warning("Findings markers missing in %s, findings not written", path)
        return False
    head, rest = content.split(FINDINGS_START, 1)
    _, tail = rest.split(FINDINGS_END, 1)
    path.write_text(head + FINDINGS_START + "\n" + text + "\n" + FINDINGS_END + tail, encoding="utf-8")
    return True
