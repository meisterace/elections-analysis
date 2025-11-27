import os
from datetime import datetime

import geopandas as gpd
import pandas as pd
from sqlalchemy import func

from core.boundary import Boundary
from core.exceptions import InvalidParameterValue
from utils.constants import CaptureStatus
from core.country import Country
from database.connection import get_db
from versions.v1.models.station_master_item import StationMasterItem
from utils.pdf_util import generate_report
from utils.voronoi_util import generate_voronoi, display_voronoi
from utils.util import find_project_root, get_country_config

wd = find_project_root()

voronoi_output_dir = f'{wd}/files/voronoi'
input_files_folder = f'{wd}/files/inputs'
boundaries_dir = f'{wd}/files/boundaries'
div_two_reports_dir = f'{wd}/files/report/div_two'
agent_allocation_form_dir = f'{wd}/files/forms/agent_allocation_form'


class DivTwo:

    def __init__(self, country_name: str, div_two_name: str):
        self.name = div_two_name
        self.country = Country(name=country_name)

    def get_boundary(self):
        file_path = f'{boundaries_dir}/{self.country.name.lower()}/div_two.geojson'
        try:
            boundary_df = gpd.read_file(file_path)
            boundary_df = boundary_df[
                boundary_df[self.country.div_two_title.upper()] == self.name.upper()
            ]
        except FileNotFoundError:
            raise InvalidParameterValue(parameter_name='country', parameter_value=self.name)

        return Boundary(boundary_df)

    def get_div_one_name(self):
        try:
            centers_info_df = pd.read_csv(f'{input_files_folder}/{self.country.name.lower()}/centres.csv')
            filtered_df = centers_info_df[centers_info_df['div_two'] == self.name.upper()].iloc[0]
            return filtered_df['div_one'].strip()
        except FileNotFoundError:
            raise InvalidParameterValue(parameter_name='country', parameter_value=self.country.name)
        except IndexError:
            raise InvalidParameterValue(parameter_name='div_two', parameter_value=self.name)

    def get_centres_data(self):
        try:
            centers_info_df = pd.read_csv(f'{input_files_folder}/{self.country.name.lower()}/centres.csv')
            centers_info_df = centers_info_df[centers_info_df['div_two'] == self.name.upper()]
            centers_info_df = centers_info_df.drop(
                columns=['name', 'country', 'div_one', 'div_two', 'div_three']
            )
        except FileNotFoundError:
            raise InvalidParameterValue(parameter_name='country', parameter_value=self.country.name)

        db_session = get_db()

        stations = db_session.query(StationMasterItem).filter(
            StationMasterItem.country == self.country.name.upper(),
            StationMasterItem.div_two == self.name.upper()
        ).order_by(
            func.concat(
                getattr(StationMasterItem, "div_three") if self.country.div_three_exists else '',
                StationMasterItem.code
            ).asc()
        ).all()

        db_session.close()

        if len(stations) == 0:
            raise InvalidParameterValue(parameter_name='div_two', parameter_value=self.name)

        data = pd.DataFrame([station.to_dict() for station in stations])
        data = pd.merge(data, centers_info_df, on="code", how="outer")

        return data

    def get_report(self, register_year, capture_status: str = CaptureStatus.ALL, output_dir: str = None):
        country_config = get_country_config(self.country.name)
        register_years = country_config['register_years']

        if register_year not in register_years:
            raise InvalidParameterValue(parameter_name='register_year', parameter_value=register_year)

        div_one_name = self.get_div_one_name()
        data = self.get_centres_data()

        register_year_index = register_years.index(register_year)
        if register_year_index == 0:
            previous_register_year = register_year
        else:
            previous_register_year = register_years[register_year_index - 1]

        if capture_status == CaptureStatus.CAPTURED:
            data = data.dropna(subset=['latitude', 'longitude'])
        elif capture_status == CaptureStatus.NOT_CAPTURED:
            data = data[data[['latitude', 'longitude']].isna().any(axis=1)]

        interest = 'voter_percentage_increase'
        data['absolute_voter_increase'] = data[register_year] - data[previous_register_year]
        data[interest] = data['absolute_voter_increase'] * 100 / data[previous_register_year]

        data['sort_key'] = data['code'].astype(str) + data['div_three'].fillna('').astype(str)
        data = data.sort_values(by='sort_key', ascending=True)
        data['no.'] = range(1, len(data) + 1)

        boundary = self.get_boundary()

        if output_dir is None:
            output_dir = f'{div_two_reports_dir}/{self.country.name.lower()}'

        date_time = datetime.now().strftime("%d-%m-%Y %H:%M:%S")

        voronoi_output_path = None
        if capture_status in [CaptureStatus.CAPTURED, CaptureStatus.ALL]:
            voronoi, _, _, _, _ = generate_voronoi(
                data_df=data,
                boundary=boundary,
                uid='name',
                value_col=interest,
                lat_col='latitude',
                lon_col='longitude',
                additional_return_columns=['no.']
            )

            voronoi_title = f'{self.name}\n{div_one_name} {self.country.div_one_title}\n{interest}'.upper()
            voronoi_output_file = f'{self.name.lower()} {date_time}'.replace('/', '_')

            voronoi_output_path = display_voronoi(
                voronoi=voronoi,
                boundary=boundary,
                interest=interest,
                title=voronoi_title,
                output_folder=output_dir,
                file_name=voronoi_output_file
            )

        if self.country.div_three_exists:
            report_data = data[['no.', 'code', 'name', 'div_three', 'latitude', 'longitude']]
            report_data = report_data.rename(columns={'div_three': self.country.div_three_title})
        else:
            report_data = data[['no.', 'code', 'name', 'latitude', 'longitude']]

        report_title = [
            f'{self.name.upper()} ({capture_status.upper().replace("_", " ")})',
            f'{div_one_name} {self.country.div_one_title}'.upper()
        ]

        report_file_name = f'{self.name.upper()} CAPTURE REPORT {date_time}'.replace('/', '_')

        report_output_path = generate_report(
            data_df=report_data,
            title=report_title,
            output_folder=output_dir,
            file_name=report_file_name,
            voronoi_file=voronoi_output_path
        )

        try:
            os.remove(voronoi_output_path)
        except Exception as e:
            pass

        return report_output_path

    def get_voronoi_diagram(self, register_year='2024'):
        country_config = get_country_config(self.country.name)
        register_years = country_config['register_years']
        if register_year not in register_years:
            raise InvalidParameterValue(parameter_name='register_year', parameter_value=register_year)

        data = self.get_centres_data()

        previous_year_index = register_years.index(register_year)
        if previous_year_index == 0:
            previous_register_year = register_year
        else:
            previous_register_year = register_years[previous_year_index - 1]

        interest = 'voter_percentage_increase'
        data['absolute_voter_increase'] = data[register_year] - data[previous_register_year]
        data[interest] = data['absolute_voter_increase'] * 100 / data[previous_register_year]

        data['sort_key'] = data['code'].astype(str) + data['div_three'].fillna('').astype(str)
        data = data.sort_values(by='sort_key', ascending=True)
        data['no.'] = range(1, len(data) + 1)

        boundary = self.get_boundary()

        voronoi, locs_in, locs_out, levels, color_map = generate_voronoi(
            data_df=data,
            boundary=boundary,
            uid='name',
            value_col=interest,
            lat_col='latitude',
            lon_col='longitude',
            additional_return_columns=['no.', 'image_url']
        )

        return voronoi.to_json(), locs_in.to_json(), locs_out.to_json(), levels, color_map

    def get_agent_allocation_form(self):
        div_one_name = self.get_div_one_name()
        data = self.get_centres_data()

        if self.country.div_three_exists:
            div_threes = data['div_three'].value_counts().reset_index()
            div_threes.columns = [self.country.div_three_title, 'polling stations']
            div_threes = div_threes.sort_values(by=self.country.div_three_title, ascending=True)
            div_threes['no.'] = range(1, len(div_threes) + 1)

            form_data = div_threes[['no.', self.country.div_three_title, 'polling stations']]
            form_data['riders'] = ' '*20

            heading = [
                'POLLING STATIONS AND RIDERS',
                f'{self.name.upper()}',
                f'{div_one_name} {self.country.div_one_title.upper()}',
            ]

            date_time = datetime.now().strftime("%d-%m-%Y %H:%M:%S")
            output_dir = f'{agent_allocation_form_dir}/{self.country.name.lower()}'
            output_file = f'{self.name.upper()} AGENT ALLOCATION REPORT {date_time}'.replace('/', '_')

            form_path = generate_report(
                data_df=form_data,
                output_folder=output_dir,
                file_name=output_file,
                title=heading
            )

            return form_path

        return None


if __name__ == '__main__':
    div_two = DivTwo('GHANA', 'ABETIFI')
    # div_two.get_report(register_year='2024', capture_status=CaptureStatus.ALL)
    # div_two.get_agent_allocation_form()
    # voronoi = div_two.get_voronoi_diagram(register_year='2020')[0]
    # print(v)

    div_two.get_boundary().display()
