import json
from datetime import datetime
from flask import request, jsonify
from core.div_two import DivTwo
from core.exceptions import MissingParameterValue


async def process_voronoi_request():
    country = request.args.get('country')
    div_two = request.args.get('div_two')
    register_year = request.args.get('register_year')

    if not country:
        raise MissingParameterValue('country')

    if not div_two:
        raise MissingParameterValue('div_two')

    if not register_year:
        raise MissingParameterValue('register_year')

    div_two_obj = DivTwo(country_name=country, div_two_name=div_two)

    voronoi, locs_in, locs_out, levels, colour_map = div_two_obj.get_voronoi_diagram(register_year=register_year)

    date_time = datetime.now().strftime("%d-%m-%Y %H:%M:%S")

    return jsonify(
        {
            'status': 'success',
            'data': {
                'voronoi': json.loads(voronoi),
                'locs_in': json.loads(locs_in),
                'locs_out': json.loads(locs_out),
                'levels': levels,
                'colour_map': colour_map,
                'time_generated': f'{date_time}'
            }
        }
    )
