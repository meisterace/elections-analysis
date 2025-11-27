from flask import Blueprint
from flask_jwt_extended import jwt_required
from versions.v1.services.report_service import process_report_request

report_bp = Blueprint('reports', __name__)


@report_bp.route('/completion_report', methods=['GET'], strict_slashes=False)
@jwt_required()
async def handle_report_request():
    return await process_report_request()
