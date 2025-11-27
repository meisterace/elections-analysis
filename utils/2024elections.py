import io
import os
import math
import json
import chardet
from pathlib import Path

import geopandas as gpd
import pandas as pd
import warnings
import shapely
import seaborn
import numpy as np

import matplotlib.pyplot as plt
from PIL import Image
from geopandas import GeoDataFrame
from matplotlib.font_manager import FontProperties
from pypdf import PdfReader, PdfWriter
from matplotlib.backends.backend_pdf import PdfPages
import matplotlib.patches as mpatches

import cartopy.crs as ccrs
from reportlab.lib.utils import ImageReader
from shapely.geometry.multipolygon import MultiPolygon
from shapely.geometry.point import Point
from typing import Optional
from shapely.ops import voronoi_diagram
from shapely.geometry import MultiPoint
from shapely.geometry import Point

from sqlalchemy import func
import re

from core.boundary import Boundary, BoundarySpan
from database.connection import get_db
from versions.v1.models.station_master_item import StationMasterItem

from datetime import date

today_str = date.today().strftime("%d.%m.%Y")

def get_abs_path(relative_path: str) -> str:
    script_dir = os.path.dirname(os.path.abspath(__file__))
    return os.path.normpath(os.path.join(script_dir, relative_path))

import matplotlib.colors as mcolors

from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import LETTER

BASE_DIR = Path(__file__).resolve().parent.parent

# COLORS = list(mcolors.TABLEAU_COLORS) + list(mcolors.CSS4_COLORS)

data_file_name = "Akwatia 2024 Stations loc"

COLORS = [
    '#1efaea', '#1f77b4', '#ff7f0e', '#2ca02c', '#d62728',
    '#8c564b', '#e377c2', '#777f7f', '#bcbd22', '#17becf',
    '#8dd3c7', '#ffaab3', '#bebada', '#fb8072', '#80b1d3',
    '#fdb462', '#b3de69', '#fccde5', '#d9d9d9', '#bc80bd',
    '#ccebc5', '#ffed6f', '#a6cee3', '#1f78b4', '#b2df8a',
    '#33a02c', '#fb9a99', '#e31a1c', '#fdbf6f', '#ff7f00',
    '#cab2d6', '#6a3d9a', '#ffff99', '#b15928', '#aec7e8',
    '#ffbb78', '#98df8a', '#ff9896', '#c5b0d5', '#c49c94',
    '#f7b6d2', '#c7c7c7', '#dbdb8d', '#9edae5', '#ccdae5',
    '#eedabc', '#efdfe5', '#eedaee', '#ffdae5', '#9467bd'
]

# Map each party code to its hex colour
party_color_map = {
    "NPP": "#0000FF",
    "NDC": "#2E8B57",
    "GCPP": "#FF0000",
    "GFP": "#009739",
    "GUM": "#800080",
    "LPG": "#00CED1",
    "NDP": "#FF0000",
    "CPP": "#008000",
    "APC": "#F69835",
    "IND": "#808080",
    "IND2": "#C0C0C0",
    "NFC": "#E5322D",
    "MFC": "#008080",
}

pattern = re.compile(r'\(\d+\)$')

# How much max jitter (in metres) you’d like, e.g. 1 m.
JITTER_METERS = 10.0
# Rough conversion: 1° ≈ 111 000 m
METRES_PER_DEGREE = 111_000

# Compute the jitter in degrees latitude
jitter_deg_lat = JITTER_METERS / METRES_PER_DEGREE


def ends_with_number(s: str) -> bool:
    return bool(pattern.search(s))


def jitter_preserve_mean(group, jitter_meters=20):
    n = len(group)
    if n == 1:
        group['latitude_jittered'] = group['latitude']
        group['longitude_jittered'] = group['longitude']
        return group

    lat0 = group['latitude'].iloc[0]
    lon0 = group['longitude'].iloc[0]

    # Approximate conversions
    jitter_deg_lat = jitter_meters / 111_000
    jitter_deg_lon = jitter_meters / (111_000 * np.cos(np.radians(lat0)))

    dlat = np.random.uniform(-jitter_deg_lat, jitter_deg_lat, size=n)
    dlon = np.random.uniform(-jitter_deg_lon, jitter_deg_lon, size=n)

    dlat -= dlat.mean()
    dlon -= dlon.mean()

    group['latitude_jittered'] = group['latitude'] + dlat
    group['longitude_jittered'] = group['longitude'] + dlon
    return group


def round_coordinates(geom, decimals=8):
    """Round the coordinates of a geometry to the specified number of decimal places."""
    if geom.is_empty:
        return geom
    if geom.geom_type == 'Point':
        return Point(round(geom.x, decimals), round(geom.y, decimals))
    elif geom.geom_type == 'MultiPoint':
        return shapely.MultiPoint([round_coordinates(point, decimals) for point in geom.geoms])
    elif geom.geom_type == 'LineString':
        return shapely.LineString([(round(x, decimals), round(y, decimals)) for x, y in geom.coords])
    elif geom.geom_type == 'MultiLineString':
        return shapely.MultiLineString([round_coordinates(line, decimals) for line in geom.geoms])
    elif geom.geom_type == 'Polygon':
        return shapely.Polygon(
            [(round(x, decimals), round(y, decimals)) for x, y in geom.exterior.coords],
            [[(round(x, decimals), round(y, decimals)) for x, y in interior.coords] for interior in geom.interiors]
        )
    elif geom.geom_type == 'MultiPolygon':
        return shapely.MultiPolygon([round_coordinates(polygon, decimals) for polygon in geom.geoms])
    else:
        raise ValueError(f"Unsupported geometry type: {geom.geom_type}")


def generate_functional_map(
        data_df: pd.DataFrame,
        boundary: Boundary,
        level: int = 0,
        lat_col: str = "latitude",
        lon_col: str = "longitude",
        buffer_size: Optional[float] = 1e-5,
        r: Optional[float] = 3e-3
):
    """Generate GeoJSON of voronoi polygons and points using lat/lon points and boundary.

    data_df : pd.DataFrame
        Pandas DataFrame of locations -- location_id, lat_col, lon_col, and optionally value_col and
        each element of additional_return_columns should be column labels of this.
    boundary : Boundary
        Representation of the boundary, which should be the first or only feature.
    uid : any
        Column label to return with each polygon
    value_col : any = None
        Column label of the values to use for the colours. If None, the colours returned are all None
    levels : list[float]
        The break points between colours as floats. If value_col is provided but this isn't,
        then 10 equal sized segments will be used between the minimum and maximum values
    lat_col : any = "latitude"
        column label for the latitude
    lon_col : any = "latitude"
        column label for the longitude
    cmap : str = "vlag"
        Name of a matplotlib colormap, used to generate the colours
    additional_return_columns : list[any] = []
        column labels for any additional columns to return
    buffer_size : float = 1e-5
        The boundary is buffered (expanded outwards) by this amount (in degrees) to make sure
        points on the boundary are included in the Voronoi algorithm.
    r : float = 3e-3
        Coincident points are spread out in a circle with this radius in the first pass. If this
        generates further coincident points, then in the subsequent pass those will be scatter by r/2 (etc).

    Returns:
        Tuple[str, matplotlib.colorbar.Colorbar] GeoJSON representation of the polygons and points,
        and the accompanying colorbar for plotting. The colour for each polygon is labelled as "colour"
        and returned in hex RGBA.
    """

    # setup
    seaborn.set_theme()
    if data_df.empty:
        raise ValueError(f"generate_functional_map: no rows in data_df (level={level})")
    # return_columns = [lat_col, lon_col, "div_one", "div_two", "div_three", "colour", "estimated_adults", "estimated_children", "estimated_male", "estimated_female"]
    return_columns = [lat_col, lon_col, "div_one", "div_two", "div_three", "colour", "name", "code", "EA Code", "row_number"]
    # return_columns = [lat_col, lon_col, "div_three", "name_base", "row_numbers", "colour"]

    shapely_geoms = [shapely.make_valid(geom) for geom in boundary.geometry]
    shapely_boundary = shapely_geoms[0] if len(shapely_geoms) == 1 else MultiPolygon(shapely_geoms)

    locations_df = (data_df.replace([np.inf, -np.inf], np.nan)
                    .dropna(subset=['latitude', 'longitude'], how='any'))

    if len(locations_df) == 0:
        pass

    if level == 0:
        local_tag = "div_one"
    elif level == 1:
        local_tag = "div_two"
    elif level == 2:
        local_tag = "div_three"

    locals = locations_df[[local_tag]].drop_duplicates()
    # ── assign each unique div_three a border colour from COLORS ──

    pd.set_option('display.max_rows', None)

    # print("length of locals", len(locals))
    # print(locals)

   #palette = seaborn.color_palette("Set3", len(locals)).as_hex()
    #locals["colour"] = COLORS[:len(locals)]

    #locations_df = locations_df.merge(locals, on=[local_tag], how="left")

    # ── If the DataFrame already has a 'colour' column, use that ──
    if "colour" not in data_df.columns:
        palette = seaborn.color_palette("Set3", len(locals)).as_hex()
        locals["colour"] = COLORS[:len(locals)]
        locations_df = locations_df.merge(locals, on=[local_tag], how="left")
    else:
       # we already computed data["colour"] above
        locations_df = data_df.copy()

    locs = gpd.GeoDataFrame(

        locations_df[return_columns],
        geometry=[
            *shapely.MultiPoint(
                [
                    (round(lon, 10), round(lat, 10)) for lon, lat in zip(locations_df[lon_col], locations_df[lat_col])
                ]
            ).geoms
        ],
    )
    if locs.empty:
        raise ValueError("generate_functional_map: no valid point geometries — nothing to Voronoi")

    boundary_buffer = shapely_boundary.buffer(buffer_size)

    # check for locations not in the boundary
    locs_geom = locs['geometry']

    idx = locs_geom.apply(lambda xx: xx.intersects(boundary_buffer))

    locs_out = locs[~idx]
    locs_in = locs[idx]

    # make copies so you don’t get the “SettingWithCopy” warning
    in_df = locs[idx].copy()
    out_df = locs[~idx].copy()

    # add a “category” column
    in_df = in_df.assign(category='in')
    out_df = out_df.assign(category='out')

    # stitch them back together
    combined = pd.concat([in_df, out_df], ignore_index=True)

    combined.to_csv('ablekuma_west_stations.csv')

    if len(locs_out) > 0:
        warnings.warn(f"{len(locs_out)} locations are not in the given boundary")

        # Print out the points outside the boundary
        print("\n--- Points outside the boundary ---")
        print(
            locs_out[[
                "code",
                "div_three",
                "name",
            ]]
            .to_string(index=False)
        )

    poly = None
    # make the voronoi polygons, using only locs_in
    done = False
    while not done:  # iterate to deal with coincident points
        try:
            poly = gpd.GeoSeries(
                [
                    *shapely.voronoi_polygons(
                        shapely.MultiPoint(locs_in["geometry"].reset_index(drop=True)),
                        extend_to=shapely_boundary
                    ).geoms,
                ],
                index=locs_in.index
            )

            done = True

        except ValueError:  # should trigger for coincident points, since locs.index will be shorter than num polygons
            for ii, i in enumerate(locs_in.index):
                clashes = []
                for j in locs_in.index[ii + 1:]:
                    if locs_in.loc[i, "geometry"] == locs_in.loc[j, "geometry"]:
                        clashes.append(j)
                if len(clashes) > 0:
                    clashes.append(i)
                    angles = [2 * math.pi / len(clashes) * k for k in range(len(clashes))]
                    for clash, angle in zip(clashes, angles):
                        x, y = locs_in.loc[clash, "geometry"].coords[0]
                        dy = r * math.sin(angle)
                        dx = r * math.cos(angle)
                        locs_in.loc[clash, "geometry"] = shapely.Point(round(x + dx, 10), round(y + dy, 10))

            r = r / 2

    # trim to boundary
    poly = poly.apply(lambda xt: shapely.intersection(shapely.make_valid(xt), shapely_boundary))

    # Round the coordinates of the polygons
    poly = poly.apply(lambda xt: round_coordinates(xt, decimals=10))

    # out = gpd.GeoDataFrame(locs_in[return_columns], geometry=poly)
    # out = gpd.GeoDataFrame(pd.concat([out, locs], ignore_index=True))
    # out['geometry'] = out['geometry'].apply(lambda xt: round_coordinates(xt, decimals=5))

    poly_gdf = gpd.GeoDataFrame(geometry=poly, crs=locs_in.crs)
    out = gpd.sjoin(locs_in, poly_gdf.set_geometry("geometry"), predicate="within", how="inner")
    out["geometry"] = poly.loc[out["index_right"]].values

    plt.clf()

    # bound = Boundary(poly_gdf)
    # bound.display()

    # suppose your GeoDataFrame is called `gdf`
    # make sure its CRS is what you want (e.g. EPSG:4326 for lon/lat)

    # print(type(out))
    # gdf = out.to_crs(epsg=4326)

    # save to GeoJSON
    out.to_file("greater_accra.geojson", driver="GeoJSON")

    return out, locs_in, locs_out


def display_functional_map(
        voronoi: GeoDataFrame,
        boundary: Boundary,
        region: str,
        title: str,
        file_name: str = None,
        country: str = "GHANA",
        level: int = 0,
        legend_location: str = "lower left",
        legend_columns=2,
        original_data = None
):
    font_path = BASE_DIR / "styling" / "fonts" / "avenir_medium.otf"
    title_font_path = BASE_DIR / "styling" / "fonts" / "avenir_black.otf"

    output_folder = Path(__file__).resolve().parent.parent / "files" / "functional_maps"
    output_folder.mkdir(parents=True, exist_ok=True)

    if boundary.max_pan == BoundarySpan.HORIZONTAL:
        landscape = True
        fig_size = (174, 115)
        cbar_orientation = 'horizontal'
    else:
        landscape = False
        fig_size = (115, 174)
        cbar_orientation = 'vertical'

    crs: ccrs.PlateCarree = ccrs.PlateCarree()

    fig, ax = plt.subplots(1, 1, figsize=fig_size, subplot_kw={'projection': crs})
    ax.axis("off")

    # Ensure content is centered by dynamically adjusting extent
    ax.set_extent([boundary.min_x, boundary.max_x, boundary.min_y, boundary.max_y], crs=crs)
    # ── semi‑transparent constituency boundary fill ── 

    # # Improve aspect ratio control
    ax.set_adjustable("datalim")
    # ax.set_aspect("auto")

    # # Plot Voronoi polygons
    # art = ax.add_geometries(
    #     voronoi.geometry,
    #     crs=crs,
    #     zorder=1
    # )

    if level == 0:
        local_tag = "div_one"
    elif level == 1:
        local_tag = "div_two"
    elif level == 2:
        local_tag = "div_three"

    colors = voronoi[[local_tag, "EA Code", "colour"]].drop_duplicates().to_dict(orient="records")
    counts = (
    original_data
    .groupby(local_tag)["code"]
    .nunique()
)
    
    orig_counts = original_data.groupby(local_tag)["code"].nunique().to_dict()

    # — 2) PS count = total station‐rows per EA —
    ps_counts = original_data.groupby(local_tag)["name"].count().to_dict()

    # — 3) PC count = distinct polling‐center codes (strip trailing letters) per EA —
    code_base = original_data["code"].str.replace(r'[A-Z]$', '', regex=True)
    pc_counts = (
        original_data
        .assign(code_base=code_base)
        .groupby(local_tag)["code_base"]
        .nunique()
        .to_dict()
    )

    legend_handles = []
    for item in colors:
        ea = item[local_tag]
        legend_handles.append(
            mpatches.Patch(
                color=item["colour"],
                label=(
                    f"{ea} "
                    f"[{item['EA Code']}]  "
                    f"({orig_counts.get(ea,0)}) "
                    f"PS:{ps_counts.get(ea,0)}  "
                    f"PC:{pc_counts.get(ea,0)}"
                ),
                alpha=0.6
            )
        )


    # Plot Voronoi polygons with individual colors
    for _, row in voronoi.iterrows():
        ax.add_geometries(
            [row.geometry],
            crs=crs,
            color=row["colour"],
            edgecolor="black",
            alpha=0.6,
            linewidth=0.5,
            zorder=1
        )

    # Count total number of unique stations (from the name column)
    station_count = original_data["name"].shape[0]

    if country.upper() == "NIGERIA":
        if level == 0:
            legend_base = "STATES"
        elif level == 1:
            legend_base = "LOCAL GOVERNMENT AREAS"
        elif level == 2:
            legend_base = "WARDS"
    elif country.upper() == "KENYA":
        if level == 0:
            legend_base = "COUNTIES"
        elif level == 1:
            legend_base = "CONSTITUENCIES"
        elif level == 2:
            legend_base = "COUNTY ASSEMBLY WARDS"
    else:  # Default to GHANA
        if level == 0:
            legend_base = "REGIONS"
        elif level == 1:
            legend_base = "CONSTITUENCIES"
        elif level == 2:
            legend_base = "ELECTORAL AREAS"

    legend_title = f"{legend_base} ({station_count})"

    ax.legend(
        handles=legend_handles,
        title=legend_title,
        loc=legend_location,  # or 'upper right', 'center right', etc.
        title_fontproperties=FontProperties(fname=font_path, size=90),
        prop=FontProperties(fname=font_path, size=60),
        handlelength=1.5,
        frameon=False,
        ncol=legend_columns
    )

    # Add labels for Voronoi cells
    thresh = 3e-4 * boundary.dataframe.union_all().area  # Threshold for labeling
    for i, row in voronoi.iterrows():
        centroid = row.geometry.centroid
        label = f"{row['code']}"
        ax.text(centroid.x, centroid.y, label, ha="center", va="center", fontsize=20)

     # --- Plot actual polling station coordinates as dots ---
    actual_lat_col = "latitude"
    actual_lon_col = "longitude"

    if "latitude_jittered" in original_data.columns:
        actual_lat_col = "latitude"
        actual_lon_col = "longitude"

        # Plot the true (non-jittered) coordinates
        ax.scatter(
            original_data[actual_lon_col],
            original_data[actual_lat_col],
            color='black',
            s=100,
            zorder=2,
            transform=crs,
            label="Actual Station"
        )

    # Add title
    plt.title(title, fontproperties=FontProperties(fname=title_font_path, size=100), pad=0)

    if file_name is None:
        file_name = region

    output_path = f'{output_folder}/{file_name.lower()}.pdf'

    # Append the plot to the existing PDF
    with PdfPages(output_path) as pdf:
        pdf.savefig(fig)

    # Close the figure to free memory
    plt.close(fig)

    # Step 2: Rotate the PDF using PyPDF2
    reader = PdfReader(output_path)
    writer = PdfWriter()

    if landscape:
        # Rotate each page in the PDF
        for page in reader.pages:
            page.rotate(90)  # Rotate 90 degrees clockwise
            writer.add_page(page)

        # Save the rotated PDF
        with open(output_path, "wb") as output_file:
            writer.write(output_file)

    add_logo(output_path, output_path)

    return output_path


def add_logo(
    input_pdf_path, output_pdf_path,
    logo_path=None,
    margin_pts: float = 500
):
    if logo_path is None:
        logo_path = BASE_DIR / 'styling' / 'logo' / 'ow_logo.png'
    else:
        logo_path = Path(logo_path)

    """
    Stamps `logo_path` in the lower-right corner of every page of `input_pdf_path`,
    writing the result to `output_pdf_path`.

    - margin_pts: space (in PDF points) between the logo and the page edges.
    """
    # 1) Read PDF
    reader = PdfReader(input_pdf_path)
    writer = PdfWriter()

    # 2) Load logo & compute its size in PDF points
    img = Image.open(logo_path)
    dpi = img.info.get('dpi', (72, 72))[0]  # use first DPI value, default 72
    logo_w_pts = (img.width / dpi * 72) * 1.0
    logo_h_pts = (img.height / dpi * 72) * 1.0
    img_reader = ImageReader(img)

    # 3) Loop pages, overlaying the logo
    for page in reader.pages:
        # a) get page dimensions
        mediabox = page.mediabox
        page_w_pts = float(mediabox.width)
        page_h_pts = float(mediabox.height)

        # b) build a small PDF in memory with just the logo
        packet = io.BytesIO()
        c = canvas.Canvas(packet, pagesize=(page_w_pts, page_h_pts))
        x = page_w_pts - logo_w_pts - margin_pts
        y = margin_pts
        c.drawImage(
            img_reader, x, y,
            width=logo_w_pts, height=logo_h_pts,
            mask='auto'
        )

        c.save()
        packet.seek(0)

        # c) merge onto the original page
        overlay_page = PdfReader(packet).pages[0]
        page.merge_page(overlay_page)
        writer.add_page(page)

    # 4) Write out the stamped PDF
    with open(output_pdf_path, "wb") as out_f:
        writer.write(out_f)


def get_div_one_data(country, region):
    # — 1) load your DB rows into a DataFrame —
    db_session = get_db()
    stations = db_session.query(StationMasterItem).filter(
        StationMasterItem.country == country.upper(),
        StationMasterItem.div_one  == region.upper()
    ).all()
    db_session.close()
    data = pd.DataFrame([s.to_dict() for s in stations])

    # — 2) normalize your key columns to uppercase/no‑spaces —
    for c in ("div_one","div_two","div_three"):
        data[c] = data[c].astype(str).str.strip().str.upper()

    # — 3) build the composite key in the DB data —
    data["__key"] = data["div_one"] + "|" + data["div_two"] + "|" + data["div_three"]

    # — 4) read the same CSV and build that same key there —
    csv = pd.read_csv(get_abs_path(
        f"../files/inputs/{country.lower()}/{data_file_name}.csv"
    ), dtype=str)
    for c in ("div_one","div_two","div_three"):
        csv[c] = csv[c].str.strip().str.upper()
    csv["__key"] = csv["div_one"] + "|" + csv["div_two"] + "|" + csv["div_three"]

    # — 5) merge in the EA Code from the CSV via our key —
    data = data.merge(
        csv[["__key","EA Code"]],
        on="__key", how="left"
    )

    # — 6) add row numbers if you need them for labels —
    data["row_number"] = range(1, len(data) + 1)

    # — 7) drop our helper key column —
    data = data.drop(columns="__key")

    return data


def get_div_one_data_2(country, div_one):
    csv_path = get_abs_path(f'../files/inputs/{country.lower()}/{data_file_name}.csv')
    data = pd.read_csv(csv_path)

    data = data[data["div_one"].str.strip().str.upper() == div_one.upper()]
    return data


def get_ea_div_two_data(country, div_two):
    csv_path = get_abs_path(f'../files/inputs/{country.lower()}/{data_file_name}.csv')
    data = pd.read_csv(csv_path)

    data = data[data["div_two"].str.strip().str.upper() == div_two.upper()]
    return data


def get_div_one_boundary(country, div_one):
    file_path = get_abs_path(f'../files/boundaries/{country.lower()}/Akawatia_extended boundary.geojson')
    boundary_df = gpd.read_file(file_path)

    div_one_title = ""
    if country.lower() == "nigeria":
        div_one_title = "STATE"
    elif country.lower() == "ghana":
        div_one_title = "REGION"
    elif country.lower() == "kenya":
        div_one_title = "COUNTY"

    boundary_df = boundary_df[
        boundary_df[div_one_title].str.upper() == div_one.upper()
    ]

    boundary = Boundary(boundary_df)

    return boundary


def get_div_two_boundary(country, div_two):
    file_path = get_abs_path(f'../files/boundaries/{country.lower()}/Akawatia_extended boundary.geojson')
    boundary_df = gpd.read_file(file_path)

    div_two_title = ""
    if country.lower() == "nigeria":
        div_two_title = "LGA"
    elif country.lower() == "ghana":
        div_two_title = "CONSTITUENCY"
    elif country.lower() == "kenya":
        div_two_title = "CONSTITUENCY"

    boundary_df = boundary_df[
        boundary_df[div_two_title].str.upper() == div_two.upper()
    ]

    boundary = Boundary(boundary_df)

    return boundary


def pc_div_one_map(country, div_one, version=1):

    data = get_div_one_data(country, div_one)
    bound = get_div_one_boundary(country, div_one)

    bound.display()
    data["geometry"] = data.apply(lambda row: Point(row["longitude_jittered"], row["latitude_jittered"]), axis=1)

    functional_map = generate_functional_map(data_df=data, boundary=bound, level=1)

    pu_title = ""
    div_one_title = ""
    if country.lower() == "nigeria":
        pu_title = "POLLING UNITS"
        div_one_title = "STATE"
    if country.lower() == "ghana":
        pu_title = "POLLING CENTERS"
        div_one_title = "REGION"
    if country.lower() == "kenya":
        pu_title = "POLLING STATIONS"
        div_one_title = "COUNTY"

    title = f"FUNCTIONAL MAP FOR {div_one.upper()} {div_one_title} - {country.upper()}\nBASED ON {pu_title}\n(WIP VERSION {version} - {today_str})"
    file_name = f"{title.replace(" ", "_").replace("\n", "_").lower()}"

    display_functional_map(
        voronoi=functional_map[0],
        boundary=bound,
        region=div_one,
        title=title,
        file_name=file_name,
        country=country.upper(),
        level=1,
        original_data=data,
    )


def ea_div_one_map(country, region, legend_location="lower left", legend_columns=2, version=1):
    data = get_div_one_data_2(country, region)

    data = data.apply(lambda col: col.str.strip() if col.dtype == "object" else col)

    bound = get_div_one_boundary(country, region)

    functional_map = generate_functional_map(data_df=data, boundary=bound, level=1)

    ea_title = ""
    div_one_title = ""
    if country.lower() == "nigeria":
        ea_title = "WARD"
        div_one_title = "STATE"
    if country.lower() == "ghana":
        ea_title = "POLLING STATIONS"
        div_one_title = "REGION"
    if country.lower() == "kenya":
        ea_title = "COUNTY ASSEMBLY WARD"
        div_one_title = "COUNTY"

    title = f"FUNCTIONAL MAP FOR {region.upper()} {div_one_title} - {country.upper()}\nBASED ON {ea_title}\n(WIP VERSION-{version} {today_str})"
    file_name = f"{title.replace(" ", "_").replace("\n", "_").lower()}"

    display_functional_map(
        voronoi=functional_map[0],
        boundary=bound,
        region=region,
        title=title,
        file_name=file_name,
        country=country.upper(),
        level=1,
        legend_location=legend_location,
        legend_columns=legend_columns,
        original_data=data, 
    )


def ea_div_two_map(country, div_two, legend_location="lower right", legend_columns=2, version=1):
    data = get_ea_div_two_data(country, div_two)

    data = data.apply(lambda col: col.str.strip() if col.dtype == "object" else col)

    bound = get_div_two_boundary(country, div_two)
    bound.display()

    functional_map = generate_functional_map(data_df=data, boundary=bound, level=2)

    ea_title = ""
    div_two_title = ""
    if country.lower() == "nigeria":
        ea_title = "WARD"
        div_two_title = "LGA"
    if country.lower() == "ghana":
        ea_title = "POLLING STATIONS"
        div_two_title = "CONSTITUENCY"
    if country.lower() == "kenya":
        ea_title = "COUNTY ASSEMBLY WARD"
        div_two_title = "COUNTY"

    title = f"FUNCTIONAL MAP FOR {div_two.upper()} {div_two_title} - {country.upper()}\nBASED ON {ea_title}\n(WIP VERSION-{version} {today_str})"
    file_name = f"{title.replace(" ", "_").replace("\n", "_").lower()}"

    display_functional_map(
        voronoi=functional_map[0],
        boundary=bound,
        region=div_two,
        title=title,
        file_name=file_name,
        country=country.upper(),
        level=2,
        legend_location=legend_location,
        legend_columns=legend_columns,
        original_data=data
    )

def pc_div_two_map(country, div_two, legend_location="lower right", legend_columns=2, version=1):
    # 1) load & strip
    data = get_ea_div_two_data(country, div_two)
    data = data.apply(lambda col: col.str.strip() if col.dtype == "object" else col)

    # ✏️ DEBUG: confirm we have rows
    print(f"[DEBUG] Rows for {div_two!r}: {len(data)}")
    if data.empty:
        raise RuntimeError(f"No polling stations found for '{div_two}'. Check your CSV filter.")

    # 2) cast coordinates to float, and drop any that are missing or invalid
    data[["latitude", "longitude"]] = data[["latitude", "longitude"]].astype(float)
    data = data.dropna(subset=["latitude", "longitude"])

    # 3) assign row numbers, groups, jitter (as before)
    data['row_number'] = range(1, len(data) + 1)
    data['coordinate_group'] = data.groupby(['latitude', 'longitude']).ngroup()
    data['latitude_jittered']  = data['latitude']
    data['longitude_jittered'] = data['longitude']


    # # 1. strip a single trailing letter A–D (if present) to get the code base:
    # data['code_base'] = data['code'].str.replace(r'([A-D])$', '', regex=True)
    #
    # # 2. strip any trailing digits to get the name base:
    # data['name_base'] = data['name'].str.replace(r'\s*\(\d+\)\s*$', '', regex=True)
    #
    # # 3. if you want a group-ID for each code‐group and each name‐group:
    # data['name_group'] = data.groupby('name_base').ngroup()
    # data['code_group'] = data.groupby('code_base').ngroup()

    data['coordinate_group'] = data.groupby(['latitude', 'longitude']).ngroup()

    data = (
    data
    .groupby('coordinate_group')
    .apply(jitter_preserve_mean)
    .reset_index(drop=True)
)
    #data['latitude_jittered'] = data['latitude']
    #data['longitude_jittered'] = data['longitude']

    # ✅ Debug print to confirm if columns are present
    print("[DEBUG] Columns after jittering:", list(data.columns))
    print("[DEBUG] Sample rows after jittering:")
    print(data.head())

    # ✅ Add the check *after* jittering
    expected = ['code', 'name', 'latitude', 'longitude', 'latitude_jittered', 'longitude_jittered', 'coordinate_group']
    if all(col in data.columns for col in expected):
        print(data[expected])
    else:
        print(f"⚠️ One or more expected columns are missing: {[c for c in expected if c not in data.columns]}")

    pd.set_option('display.max_columns', None)
    pd.set_option('display.expand_frame_repr', False)  # don’t wrap to new lines
    pd.set_option('display.width', 500)
    pd.set_option('display.max_rows', None)

    # desired_positions = [31, 32, 40, 41, 60, 61, 62, 63, 71, 72, 73, 74, 75, 76, 77, 78, 131, 132, 162, 163]
    # subset_by_pos = data.iloc[desired_positions]
    #
    jittered_dir = BASE_DIR / "files" / "functional_maps" / "jittered"
    jittered_dir.mkdir(parents=True, exist_ok=True)

    jittered_csv_path = jittered_dir / f"{div_two.lower()}_jittered.csv"
    data.to_csv(jittered_csv_path, index=False)


    # 1) Define which columns hold party votes
    party_cols = ["NPP","NDC","GCPP","GFP","GUM","LPG","NDP","CPP","APC","INDKK","INDGTBA","INDNKB","INDAJKK"]

    # 2) Ensure they’re numeric (fill missing with 0)
    data[party_cols] = (
        data[party_cols]
        .apply(pd.to_numeric, errors="coerce")
        .fillna(0)
        .astype(int)
    )

    # 3) Compute the winner per station
    data["winning_party"] = data[party_cols].idxmax(axis=1)

    # 4) Map to our hex colours
    data["colour"] = data["winning_party"].map(party_color_map)

    # 5) Now build the GeoDataFrame geometry
    bound = get_div_two_boundary(country, div_two)
    bound.display()
    data["geometry"] = data.apply(lambda row: Point(
        row["longitude_jittered"], row["latitude_jittered"]
    ), axis=1)

    # 6) Call generate_functional_map as before
    functional_map = generate_functional_map(
        data_df=data,
        boundary=bound,
        level=2,
        lat_col="latitude_jittered",
        lon_col="longitude_jittered",
    )

    pc_title = ""
    div_two_title = ""
    if country.lower() == "nigeria":
        pc_title = "POLLING UNITS"
        div_two_title = "LGA"
    if country.lower() == "ghana":
        pc_title = "POLLING STATION RESULTS"
        div_two_title = "CONSTITUENCY"
    if country.lower() == "kenya":
        pc_title = "POLLING STATIONS RESULTS"
        div_two_title = "COUNTY"

    title = f"FUNCTIONAL MAP FOR {div_two.upper()} {div_two_title} - {country.upper()}\nBASED ON {pc_title}\n(WIP VERSION-{version} {today_str})"
    file_name = f"{title.replace(" ", "_").replace("\n", "_").lower()}"

    display_functional_map(
        voronoi=functional_map[0],
        boundary=bound,
        region=div_two,
        title=title,
        file_name=file_name,
        country=country.upper(),
        level=2,
        legend_location=legend_location,
        legend_columns=legend_columns,
        original_data=data
    )


def pc_country_map(country, version=1):
    file_path = get_abs_path(f'../files/boundaries/{country.lower()}/Akawatia_extended boundary.geojson')
    boundary_df = gpd.read_file(file_path)
    bound = Boundary(boundary_df)

    raw = open(file_path, 'rb').read(100_000)
    detected = chardet.detect(raw)

    csv_path = get_abs_path(f'../files/inputs/{country.lower()}/{data_file_name}.csv')
    data = pd.read_csv(csv_path)

    data = data.apply(lambda col: col.str.strip() if col.dtype == "object" else col)
    data["geometry"] = data.apply(lambda row: Point(row["longitude_jittered"], row["latitude_jittered"]), axis=1)

    functional_map = generate_functional_map(data_df=data, boundary=bound, level=0)

    pc_title = ""
    if country.lower() == "nigeria":
        pc_title = "POLLING UNITS"
    if country.lower() == "ghana":
        pc_title = "POLLING CENTERS"
    if country.lower() == "kenya":
        pc_title = "POLLING STATIONS"

    title = f"FUNCTIONAL MAP FOR {country.upper()}\nBASED ON {pc_title}\n(WIP VERSION-{version} {today_str})"
    file_name = f"{title.replace(" ", "_").replace("\n", "_").lower()}"

    display_functional_map(
        voronoi=functional_map[0],
        boundary=bound,
        region="region",
        title=title,
        file_name=file_name,
        country=country.upper(),
        level=0
    )


def ea_country_map(country, version=1):
    file_path = get_abs_path(f'../files/boundaries/{country.lower()}/Akawatia_extended boundary.geojson')
    boundary_df = gpd.read_file(file_path)
    bound = Boundary(boundary_df)

    csv_path = get_abs_path(f'../files/inputs/{country.lower()}/{data_file_name}.csv')
    data = pd.read_csv(csv_path)

    data = data.apply(lambda col: col.str.strip() if col.dtype == "object" else col)
    data["geometry"] = data.apply(lambda row: Point(row["longitude_jittered"], row["latitude_jittered"]), axis=1)

    functional_map = generate_functional_map(data_df=data, boundary=bound, level=0)

    ea_title = ""
    if country.lower() == "nigeria":
        ea_title = "WARDS"
    if country.lower() == "ghana":
        ea_title = "POLLING STATIONS"
    if country.lower() == "kenya":
        ea_title = "COUNTY ASSEMBLY WARDS"

    title = f"FUNCTIONAL MAP FOR {country.upper()}\nBASED ON {ea_title}\n(WIP VERSION-{version} {today_str})"
    file_name = f"{title.replace(" ", "_").replace("\n", "_").lower()}"

    display_functional_map(
        voronoi=functional_map[0],
        boundary=bound,
        region="region",
        title=title,
        file_name=file_name,
        country=country.upper(),
        level=0
    )


if __name__ == "__main__":
    _country = "GHANA"
    _div_one = "EASTERN"
    _div_two = "AKWATIA"
    

    #pc_div_one_map(_country, _div_one)

    # ea_div_one_map(
    #     _country,
    #     _div_one,
    #     legend_location="upper right",
    #     legend_columns=3,
    #     version=5
    # )

    # ea_country_map(_country, version=1)

    # pc_country_map(_country, version=2)

    #ea_div_two_map(_country, _div_two)
    #python -m utils.2024elections
    pc_div_two_map(_country, _div_two)
