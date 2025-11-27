from flask import Blueprint
from flask_jwt_extended import jwt_required
from versions.v1.services.config_service import process_config_request

config_bp = Blueprint('config', __name__)


@config_bp.route('/<string:country>', methods=['GET'], strict_slashes=False, endpoint='Get Country Config')
@jwt_required()
async def handle_config_request(country):
    return await process_config_request(country)
