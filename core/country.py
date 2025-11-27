from core.boundary import Boundary
from core.exceptions import InvalidParameterValue
from database.connection import get_db
from sqlalchemy import func

import geopandas as gpd
import pandas as pd

from versions.v1.models.station_master_item import StationMasterItem
from utils.util import find_project_root, get_country_config

wd = find_project_root()

input_files_folder = f'{wd}/files/inputs'
boundaries_folder = f'{wd}/files/boundaries'


class Country:

    def __init__(self, name: str):
        country_config = get_country_config(name)

        self.name = name
        self.div_one_title = country_config['div_one_title']
        self.div_two_title = country_config['div_two_title']
        self.div_three_title = country_config['div_three_title']
        self.div_three_exists = country_config['div_three_exists']

    def get_boundary(self):
        file_path = f'{boundaries_folder}/{self.name.lower()}/div_zero.geojson'
        try:
            boundary_df = gpd.read_file(file_path)
        except FileNotFoundError:
            raise InvalidParameterValue(parameter_name='country', parameter_value=self.name)

        return Boundary(boundary_df)

    def get_centres_data(self):
        try:
            centers_info_df = pd.read_csv(f'{input_files_folder}/{self.name.lower()}/centres.csv')
            centers_info_df = centers_info_df.drop(
                columns=['name', 'country', 'div_one', 'div_two', 'div_three']
            )
        except FileNotFoundError:
            raise InvalidParameterValue(parameter_name='country', parameter_value=self.name)

        db_session = get_db()

        stations = db_session.query(StationMasterItem).filter(
            StationMasterItem.country == self.name.upper(),
        ).order_by(
            func.concat(
                StationMasterItem.div_one,
                getattr(StationMasterItem, "div_three") if self.div_three_exists else '',
                StationMasterItem.code
            ).asc()
        ).all()

        db_session.close()

        if len(stations) == 0:
            raise InvalidParameterValue(parameter_name='country', parameter_value=self.name)

        data = pd.DataFrame([station.to_dict() for station in stations])
        data = pd.merge(data, centers_info_df, on="code", how="outer")

        return data

    def get_div_levels(self):
        try:
            centers_info_df = pd.read_csv(f'{input_files_folder}/{self.name.lower()}/centres.csv')

            # Group by 'div_one' and 'div_two', then create nested dictionaries for 'div_three'
            category_items_dict = (
                centers_info_df.groupby(['div_one', 'div_two'])['div_three']
                .unique()
                .apply(lambda lst: [item.strip() for item in lst if isinstance(item, str)])  # Strip spaces
                .unstack()
                .apply(lambda col: col.dropna().to_dict(), axis=1)
                .to_dict()
            )

            # Strip spaces from the first-level keys
            category_items_dict = {
                key.strip(): {subkey.strip(): value for subkey, value in subdict.items() if isinstance(subkey, str)}
                for key, subdict in category_items_dict.items() if isinstance(key, str)
            }

            return category_items_dict

        except FileNotFoundError:
            raise InvalidParameterValue(parameter_name='country', parameter_value=self.name)

    def get_stations_list(self):
        try:
            centers_info_df = pd.read_csv(f'{input_files_folder}/{self.name.lower()}/centres.csv')
            list_of_dicts = (centers_info_df[['code', 'name', 'country', 'div_one', 'div_two', 'div_three']]
                             .to_dict(orient="records"))

            return list_of_dicts
        except FileNotFoundError:
            raise InvalidParameterValue(parameter_name='country', parameter_value=self.name)


if __name__ == '__main__':
    country = Country('Ghana')
    print(country.get_div_levels())
