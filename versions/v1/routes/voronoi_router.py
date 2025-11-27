from flask import Blueprint
from versions.v1.services.voronoi_service import process_voronoi_request

voronoi_bp = Blueprint('voronoi', __name__)


@voronoi_bp.route('', methods=['GET'])
async def handle_voronoi():
    return await process_voronoi_request()
