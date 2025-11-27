from flask import Blueprint
from flask_jwt_extended import jwt_required
from versions.v1.services.division_service import process_division_request

divisions_bp = Blueprint('divisions', __name__)


@divisions_bp.route('/<string:country>', methods=['GET'], strict_slashes=False, endpoint='Get Country Divisions')
@jwt_required()
async def handle_division_request(country):
    return await process_division_request(country)
