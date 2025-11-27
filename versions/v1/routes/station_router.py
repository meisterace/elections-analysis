from flask import Blueprint
from flask_jwt_extended import jwt_required
from versions.v1.services.stations_service import handle_station_request

station_bp = Blueprint('stations', __name__)


@station_bp.route('/<string:station_type>', methods=['GET', 'POST', 'PATCH'], strict_slashes=False)
@jwt_required()
async def handle_station(station_type):
    return await handle_station_request(station_type)
