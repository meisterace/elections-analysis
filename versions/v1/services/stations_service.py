import json
import pandas as pd
from flask import jsonify, request
from werkzeug.exceptions import MethodNotAllowed

from core.containers import DoSpace
from core.country import Country
from core.exceptions import MissingParameterValue, DataMissMatchError
from core.exceptions import InvalidParameterValue
from database.connection import get_db
from integrations.monday.monday_core import send_to_monday
from utils.constants import StationType
from utils.validation_util import validate_station
from versions.v1.models.station_log_item import StationLogItem
from versions.v1.models.station_master_item import StationMasterItem


def post_stations(station_type, pass_key, agent_id, agent_name, station_details, station_images):
    db_session = get_db()
    container = DoSpace()

    stored_stations = []
    details = []

    for index, detail in enumerate(station_details):
        details.append(detail)

        if station_type == StationType.MASTER:
            station = StationMasterItem(
                **json.loads(detail)
            )
        else:
            station = StationLogItem(
                pass_key=pass_key,
                agent_id=agent_id,
                agent_name=agent_name,
                **json.loads(detail)
            )

        station.set_maps_link()
        image = station_images[index]

        if image is None or image.content_type is None or image.stream.readable() is False or image.filename == '':
            storage_name, storage_url = None, None
        else:
            storage_name, storage_url = container.store_file(image, station.code)
            if storage_name is None:
                continue

        station.image_name, station.image_url = storage_name, storage_url

        db_session.add(station)
        db_session.commit()

        stored_stations.append(
            {
                "code": station.code,
                "stamp_time": station.stamp_time,
                "time_submitted": station.time_submitted,
            }
        )

        if station_type == StationType.LOG:
            validate_station(station.country, station.code)
            send_to_monday(station.to_dict())

    db_session.close()

    return stored_stations


def get_stations(station_type, country, div_one=None, div_two=None, div_three=None, code=None, status=None):

    if country is None:
        raise MissingParameterValue("country")

    if station_type == StationType.LIST:
        country_obj = Country(country)
        stations_list = country_obj.get_stations_list()
        return stations_list

    db_session = get_db()

    model = StationMasterItem if station_type == StationType.MASTER else StationLogItem
    query = db_session.query(model).filter(model.country == country.upper())

    # Apply optional filters before execution
    if div_one:
        query = query.filter(model.div_one.in_([i.strip().upper() for i in div_one.split(',')]))
    if div_two:
        query = query.filter(model.div_two.in_([i.strip().upper() for i in div_two.split(',')]))
    if div_three:
        query = query.filter(model.div_three.in_([i.strip().upper() for i in div_three.split(',')]))
    if code:
        query = query.filter(model.code.in_([i.strip().upper() for i in code.split(',')]))
    if status:
        query = query.filter(model.status.in_([i.strip().upper() for i in status.split(',')]))

    stations = query.all()
    db_session.close()

    return [station.to_dict() for station in stations]


def patch_stations(station_type, updates_list):
    updated_stations = []

    db_session = get_db()
    for station_update in updates_list:
        station_id = station_update.get('id', None)

        if not station_id:
            continue

        model = StationMasterItem if station_type == StationType.MASTER else StationLogItem
        station = db_session.query(model).filter(model.id == station_id).first()

        if not station:
            continue

        for key, value in station_update.items():
            if hasattr(station, key):  # Check if the attribute exists
                setattr(station, key, value)

        updated_stations.append(station_id)

    db_session.commit()
    db_session.close()

    return updated_stations


def set_master_list(country: str):
    # Define the file path
    stations_file_path = f'files/inputs/{country.lower()}/centres.csv'

    # Read the CSV file into a Pandas DataFrame
    df = pd.read_csv(stations_file_path)

    # Iterate over the rows in the DataFrame
    for _, row in df.iterrows():
        center = StationMasterItem(
            code=row[0].strip(),
            name=row[1].strip(),
            country=row[2].strip(),
            div_one=row[3].strip(),
            div_two=row[4].strip(),
            div_three=row[5].strip()
        )

        db_session = get_db()
        try:
            db_session.add(center)
            db_session.commit()
        except Exception as e:
            db_session.rollback()
            raise e
        finally:
            db_session.close()


async def handle_station_request(station_type):

    if station_type not in {StationType.LIST, StationType.MASTER, StationType.LOG}:
        raise InvalidParameterValue(
            message="Invalid value for 'station_type': station_type must be 'log' or 'master' or list."
        )

    if request.method == 'GET':
        country = request.args.get('country')
        div_one = request.args.get('div_one')
        div_two = request.args.get('div_two')
        div_three = request.args.get('div_three')
        code = request.args.get('code')
        status = request.args.get('status')

        station_list = get_stations(
            station_type=station_type,
            country=country,
            div_one=div_one,
            div_two=div_two,
            div_three=div_three,
            code=code,
            status=status
        )

        return jsonify(
            {
                'status': 'success',
                'stations': station_list
            }
        ), 200

    elif request.method == 'POST':
        if station_type in [StationType.MASTER, StationType.LIST]:
            raise MethodNotAllowed()

        elif station_type == StationType.LOG:
            station_details = request.form.getlist('details')
            station_images = request.files.getlist('images')
            agent_name = request.form.get('agentName')
            agent_id = request.form.get('agentId')
            pass_key = request.form.get('passKey')

            if agent_name is None:
                raise MissingParameterValue("agent_name")

            if agent_id is None:
                raise MissingParameterValue("agent_id")

            if pass_key is None:
                raise MissingParameterValue("pass_key")

            if len(station_details) != len(station_images):
                raise DataMissMatchError(
                    f"Length of station images ({len(station_details)}) must match length of station details ({len(station_images)})."
                )

            stored_stations = post_stations(
                station_type=station_type,
                pass_key=pass_key,
                agent_id=agent_id,
                agent_name=agent_name,
                station_details=station_details,
                station_images=station_images
            )

            return jsonify(
                {
                    'status': 'success',
                    'stored_stations': stored_stations
                }
            ), 200

    elif request.method == 'PATCH':
        if station_type in [StationType.MASTER, StationType.LIST]:
            raise MethodNotAllowed()

        if not request.is_json:
            return jsonify({
                'status': 'failed',
                'error': 'Missing JSON in request'
            }), 400

        stations_updates = request.get_json().get('stations', [])
        if not isinstance(stations_updates, list):
            return jsonify({
                'status': 'failed',
                'error': 'Invalid JSON format'
            }), 400

        updated_stations = patch_stations(
            station_type,
            stations_updates
        )

        return jsonify({
            'status': 'success',
            'updated_stations': updated_stations
        }), 200

