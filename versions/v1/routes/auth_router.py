from flask_jwt_extended import jwt_required
from flask import Blueprint
from versions.v1.services.auth_service import process_pass_key_request
from versions.v1.services.auth_service import process_access_token_request

auth_bp = Blueprint('auth', __name__)


@auth_bp.route('access_token', methods=['GET'], endpoint='Get Access Token')
async def get_access_token():
    return await process_access_token_request()


@auth_bp.route('pass_key', methods=['GET'], endpoint='Get Pass Key')
@jwt_required()
async def get_pass_key():
    return await process_pass_key_request()
