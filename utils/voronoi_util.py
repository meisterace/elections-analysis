import math
from pathlib import Path

import geopandas as gpd
import pandas as pd
import warnings
import shapely
import seaborn

import matplotlib.pyplot as plt
import matplotlib.colors as mplc
from geopandas import GeoDataFrame
from pypdf import PdfReader, PdfWriter
from matplotlib.backends.backend_pdf import PdfPages

import cartopy.crs as ccrs
from shapely.geometry.multipolygon import MultiPolygon
from shapely.geometry.point import Point
from typing import Any, List, Optional

from core.boundary import Boundary, BoundarySpan

levels_pct = [
    -100, -50., -20., -15., -10., -8., -6., -4., -2., 0., 2., 4., 6, 8, 10, 15, 20, 50, 100
]


class CustomNorm(mplc.BoundaryNorm):
    def __call__(self, *args, **kwargs):
        tmp = super().__call__(*args, **kwargs)
        return tmp / self.N


def round_coordinates(geom, decimals=5):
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


def generate_color_map(levels, c_palette='vlag'):
    """
    Generates a JSON color map mapping each level interval to a hex color,
    including colors for values below and above the levels.

    :param c_palette: Seaborn or Matplotlib color palette.
    :param levels: List of level boundaries (must be sorted).
    :return: JSON string containing the color map.
    """

    temp_levels = [*levels]
    temp_levels.insert(0, temp_levels[0]-100)
    temp_levels.append(temp_levels[-1]+100)

    # Create a colormap from the palette
    c_map = seaborn.color_palette(c_palette, as_cmap=True)

    # Normalize levels for mapping colors
    levels_norm = CustomNorm(temp_levels, ncolors=len(temp_levels) + 1, extend="both")

    # Generate colors for each level interval
    color_map = []

    # Assign color for values **below** the lowest bound
    lowest_color = mplc.to_hex(c_map(levels_norm(temp_levels[0])))  # Use a slightly lower value
    color_map.append({'colour': lowest_color, 'range': [None, temp_levels[1]]})

    # Assign colors for **defined intervals**
    for i in range(1, len(temp_levels)-1):
        normalized_value = levels_norm((temp_levels[i] + temp_levels[i + 1]) / 2)  # Mid-point normalization
        color_hex = mplc.to_hex(c_map(normalized_value))  # Convert to hex
        color_map.append({'colour': color_hex, 'range': [temp_levels[i], temp_levels[i + 1]]})

    # # Assign color for values **above** the highest bound
    highest_color = mplc.to_hex(c_map(levels_norm(temp_levels[-1])))  # Use a slightly higher value
    color_map.append({'colour': highest_color, 'range': [temp_levels[-2], None]})

    # Convert dictionary to JSON
    return color_map


def generate_voronoi(
        data_df: pd.DataFrame,
        boundary: Boundary,
        uid: Any,
        value_col: Optional[Any] = None,
        levels: Optional[List[float]] = None,
        lat_col: Optional[Any] = "latitude",
        lon_col: Optional[Any] = "longitude",
        c_palette: Optional[str] = "vlag",
        additional_return_columns: Optional[List[Any]] = [],
        buffer_size: Optional[float] = 1e-5,
        r: Optional[float] = 3e-3):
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
    return_columns = [uid, value_col, lat_col, lon_col, "colour"] + additional_return_columns

    shapely_geoms = [shapely.make_valid(geom) for geom in boundary.geometry]
    shapely_boundary = shapely_geoms[0] if len(shapely_geoms) == 1 else MultiPolygon(shapely_geoms)

    locations_df = data_df.dropna(subset=['latitude', 'longitude'], how='any')
    if len(locations_df) == 0:
        pass

    if value_col is not None and levels is None:
        # infer the levels
        levels = levels_pct

    c_map = seaborn.color_palette(c_palette, as_cmap=True)
    if value_col is not None:
        levels_norm = CustomNorm(levels, ncolors=len(levels) + 1, extend="both")
        normalized_values = levels_norm(locations_df[value_col])
        tmp = c_map(normalized_values)
        colours = [mplc.to_hex(tmp[i, :]) for i in range(len(tmp))]
    else:
        colours = ['#3c3cff' for i in range(len(locations_df))]

    locations_df["colour"] = colours

    locs = gpd.GeoDataFrame(
        locations_df[return_columns],
        geometry=[
            *shapely.MultiPoint(
                [
                    (round(lon, 5), round(lat, 5)) for lon, lat in zip(locations_df[lon_col], locations_df[lat_col])
                ]
            ).geoms
        ],
    )

    boundary_buffer = shapely_boundary.buffer(buffer_size)

    # check for locations not in the boundary
    locs_geom = locs['geometry']

    idx = locs_geom.apply(lambda xx: xx.intersects(boundary_buffer))

    locs_out = locs[~idx]
    locs_in = locs[idx]

    if len(locs_out) > 0:
        warnings.warn(f"{len(locs_out)} locations are not in the given boundary")

    if len(locations_df) <= 5:
        _2020_voters, _2024_voters = data_df['2020'].sum(), data_df['2024'].sum()
        percentage_increase = (_2024_voters - _2020_voters)*100/_2020_voters

        v_data = {'geometry': [shapely_boundary], value_col: [percentage_increase]}
        for item in return_columns:
            if item not in v_data.keys():
                v_data[item] = ['']

        voronoi = GeoDataFrame(v_data)
        colour_map = generate_color_map(levels, c_palette)

        return voronoi, locs_in, locs_out, levels, colour_map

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
                        locs_in.loc[clash, "geometry"] = shapely.Point(round(x + dx, 5), round(y + dy, 5))

            r = r / 2

    # trim to boundary
    poly = poly.apply(lambda xt: shapely.intersection(shapely.make_valid(xt), shapely_boundary))

    # Round the coordinates of the polygons
    poly = poly.apply(lambda xt: round_coordinates(xt, decimals=5))

    out = gpd.GeoDataFrame(locs_in[return_columns], geometry=poly)

    # out = gpd.GeoDataFrame(pd.concat([out, locs], ignore_index=True))

    # Round the coordinates of all geometries in the final output
    out['geometry'] = out['geometry'].apply(lambda xt: round_coordinates(xt, decimals=5))

    plt.clf()

    colour_map = generate_color_map(levels, c_palette)

    return out, locs_in, locs_out, levels, colour_map


def display_voronoi(
        voronoi: GeoDataFrame,
        boundary: Boundary,
        interest: str,
        levels: list = None,
        output_folder: str = '',
        file_name: str = '',
        title: str = '',
        c_palette: Optional[str] = "vlag",
        crs: ccrs.PlateCarree = ccrs.PlateCarree()):
    """
    Display a GeoJSON dictionary on a plane background using Cartopy.

    Parameters:
        :param c_palette:
        :param levels:
        :param interest:
        :param title:
        :param output_folder:
        :param file_name:
        :param boundary:
        :param crs:
        :param voronoi:
    """

    output_folder_path = Path(output_folder)
    output_folder_path.mkdir(parents=True, exist_ok=True)

    if levels is None:
        levels = levels_pct

    if boundary.max_pan == BoundarySpan.HORIZONTAL:
        landscape = True
        fig_size = (11, 8.5)
        cbar_orientation = 'horizontal'
    else:
        landscape = False
        fig_size = (8.5, 11)
        cbar_orientation = 'vertical'

    fig, ax = plt.subplots(1, 1, figsize=fig_size, subplot_kw={'projection': crs})
    ax.set_facecolor("lightblue")  # Light blue for water or sky
    ax.axis("off")

    # Ensure content is centered by dynamically adjusting extent
    ax.set_extent([boundary.min_x, boundary.max_x, boundary.min_y, boundary.max_y], crs=crs)

    # # Improve aspect ratio control
    ax.set_adjustable("datalim")
    # ax.set_aspect("auto")

    c_map = seaborn.color_palette(c_palette, as_cmap=True)
    levels_norm = CustomNorm(levels, ncolors=len(levels) + 2, extend="both")

    # Plot Voronoi polygons
    art = ax.add_geometries(
        voronoi.geometry,
        crs=crs,
        cmap=c_map,
        norm=levels_norm,
        array=voronoi[interest],
        zorder=1
    )

    # Create figure and color bar
    cbar = fig.colorbar(
        mappable=art,
        orientation=cbar_orientation,
        ticks=levels,
        fraction=0.04,
        pad=0.05
    )

    cbar.ax.tick_params(labelsize=6)

    # Add labels for Voronoi cells
    thresh = 3e-4 * boundary.dataframe.union_all().area  # Threshold for labeling
    for i, row in voronoi.iterrows():
        if row.geometry.area > thresh:
            centroid = row.geometry.centroid
            ax.text(centroid.x, centroid.y, row['no.'], ha="center", va="center", fontsize=5)

    # Add title
    title = title.replace('_', ' ').upper()
    plt.title(title, fontweight='bold', fontname='Helvetica', fontsize='large')

    output_path = f'{output_folder}/{file_name}.pdf'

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

    return output_path
