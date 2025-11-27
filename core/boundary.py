import geopandas as gpd
from geopandas import GeoDataFrame
from matplotlib import pyplot as plt
from shapely.geometry.multipoint import MultiPoint
from shapely.geometry.multipolygon import MultiPolygon
from shapely.ops import unary_union


class BoundarySpan:
    VERTICAL = 'vertical'
    HORIZONTAL = 'horizontal'


class Boundary:

    def __init__(self, geometry: GeoDataFrame):
        self.dataframe = geometry
        self.geometry = geometry.geometry

        # Combine all the geometries
        combined_geom = unary_union(self.geometry)

        # Get the bounding box extremes: (min_x, min_y, max_x, max_y)
        overall_bounds = combined_geom.bounds
        self.min_x, self.min_y, self.max_x, self.max_y = overall_bounds

        # Compute the span for each direction
        x_span = self.max_x - self.min_x
        y_span = self.max_y - self.min_y

        print(f"x_span: {x_span}", f"y_span: {y_span}")

        # Set the maximum span direction
        self.max_pan = BoundarySpan.VERTICAL if abs(y_span)/abs(x_span) > 0.8 else BoundarySpan.HORIZONTAL

    def display(self, fill_color='green', edge_color='white', line_width=1, point_marker='o', marker_size=5):
        # Create a plot
        fig, ax = plt.subplots(figsize=(10, 10))
        ax.axis('off')

        for geom in self.geometry:
            if geom is None:
                continue  # Skip missing geometries

            # Check if the geometry is a MultiPolygon
            if isinstance(geom, MultiPolygon):
                # Plot each polygon in the MultiPolygon
                for polygon in geom.geoms:  # Extract individual polygons
                    gpd.GeoSeries([polygon]).plot(
                        ax=ax, color=fill_color, edgecolor=edge_color, linewidth=line_width
                    )

            # Check if the geometry is a MultiPoint
            elif isinstance(geom, MultiPoint):
                # Compute the convex hull of the MultiPoint
                boundary = geom.convex_hull  # Use the .convex_hull attribute
                # Plot the boundary
                gpd.GeoSeries([boundary]).plot(
                    ax=ax, color=fill_color, edgecolor=edge_color, linewidth=line_width
                )
                # Plot the individual points
                gpd.GeoSeries(list(geom.geoms)).plot(
                    ax=ax, color=fill_color, marker=point_marker, markersize=marker_size
                )

            else:
                # Plot the geometry directly
                gpd.GeoSeries([geom]).plot(
                    ax=ax, color=fill_color, edgecolor=edge_color, linewidth=line_width
                )

        # Hide the boundary lines (spines)
        for spine in ax.spines.values():
            spine.set_visible(False)

        plt.show()
