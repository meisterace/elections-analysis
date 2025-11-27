import os
import shutil
from datetime import datetime
from pathlib import Path

from flask import request, send_file, after_this_request
from core.div_two import DivTwo
from core.country import Country
from core.exceptions import MissingParameterValue
from core.exceptions import InvalidParameterValue
from utils.constants import CaptureStatus
from utils.pdf_util import zip_folder
from utils.util import find_project_root

wd = find_project_root()
div_one_reports_dir = f'{wd}/files/report/div_one'


async def process_report_request():
    country = request.args.get('country')
    div_one = request.args.get('div_one')
    div_two = request.args.get('div_two')
    register_year = request.args.get('register_year')
    capture_status = request.args.get('capture_status', CaptureStatus.ALL)

    if country is None:
        raise MissingParameterValue('country')

    if register_year is None:
        raise MissingParameterValue('register_year')

    try:
        date_time = datetime.now().strftime("%d-%m-%Y %H:%M:%S")

        if div_one is not None:
            country_obj = Country(name=country)
            div_levels = country_obj.get_div_levels()

            if div_one.upper() not in div_levels.keys():
                raise InvalidParameterValue(parameter_name='div_one', parameter_value=div_one)

            output_dir = f'{div_one_reports_dir}/{country.lower()}/{div_one.lower().replace("/", "_")} {date_time}'
            Path(output_dir).mkdir(parents=True, exist_ok=True)

            div_twos = div_levels[div_one.upper()]
            for div_two in div_twos:
                div_two_obj = DivTwo(country_name=country, div_two_name=div_two)
                div_two_obj.get_report(register_year=register_year, capture_status=capture_status, output_dir=output_dir)

            archive_path = f'{div_one_reports_dir}/{country.lower()}/{div_one} {date_time}'
            zip_folder(output_dir, archive_path)

            shutil.rmtree(output_dir)

            file_path = f'{archive_path}.zip'

        elif div_two is not None:
            div_two_obj = DivTwo(country_name=country, div_two_name=div_two)
            file_path = div_two_obj.get_report(register_year=register_year, capture_status=capture_status)
        else:
            raise MissingParameterValue("Missing parameter values: 'div_one' or 'div_two' is required.")

        @after_this_request
        def remove_file(response):
            try:
                os.remove(file_path)
            except Exception as e:
                pass

            return response

        return send_file(file_path, as_attachment=True)

    except Exception as e:
        raise e
