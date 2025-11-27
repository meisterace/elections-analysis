from flask import Blueprint
from flask_jwt_extended import jwt_required
from versions.v1.services.forms_service import process_agent_allocation_form_request

form_bp = Blueprint('forms', __name__)


@form_bp.route('/agent_allocation_form', methods=['GET'], strict_slashes=False)
@jwt_required()
async def handle_agent_allocation_report_request():
    return await process_agent_allocation_form_request()
