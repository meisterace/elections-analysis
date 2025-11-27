from sqlalchemy.orm import Session
from database.connection import get_db
from versions.v1.models.station_master_item import StationMasterItem


def process_station(station: StationMasterItem, session: Session):

    number_logs = len(station.logs)

    if number_logs == 0:
        selected = None
    elif number_logs == 1:
        selected = station.logs[0]
        station.selection_scheme = "ONLY ITEM AVAILABLE"
        station.accuracy = 'FINE'
    else:
        logs = station.logs
        selected = next((log for log in logs if log.source == 'FINDER_APP' and log.source_mode == 1), None)
        if not selected:
            selected = logs[0]

        station.selection_scheme = "MOST CURRENT"
        station.accuracy = 'FINE'

    if selected:
        station.latitude = selected.latitude
        station.longitude = selected.longitude
        station.altitude = selected.altitude
        station.maps_link = selected.maps_link
        station.image_name = selected.image_name
        station.image_url = selected.image_url
        station.selection_scheme = "ONLY ITEM AVAILABLE"
        station.accuracy = 'FINE'

        session.commit()


def validate_station(country: str, code: str):
    db_session = get_db()

    try:
        station = db_session.query(StationMasterItem).filter(
            StationMasterItem.code == code.upper(),
            StationMasterItem.country == country.upper(),
        ).first()

        process_station(station, db_session)
    except Exception:
        db_session.rollback()
    finally:
        db_session.close()


def validate_admin_level_2(country: str, div_two: str):

    db_session = get_db()

    stations = db_session.query(StationMasterItem).filter(
        StationMasterItem.country == country.upper(),
        StationMasterItem.div_two == div_two.upper()
    ).all()

    stations_count = len(stations)
    count = 0

    for station in stations:
        count += 1

        try:
            process_station(station, db_session)
        except Exception:
            db_session.rollback()

        print(f'\r{count}/{stations_count}{' ' * 10}', end='', flush=True)

    db_session.close()


def validate_country(country: str):
    db_session = get_db()

    stations = db_session.query(StationMasterItem).filter(
        StationMasterItem.country == country.upper()
    ).all()

    stations_count = len(stations)
    count = 0

    for station in stations:
        count += 1

        try:
            process_station(station, db_session)
        except Exception as e:
            db_session.rollback()

        print(f'\r{count}/{stations_count}{' '*10}', end='', flush=True)

    db_session.close()
