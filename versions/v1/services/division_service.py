from flask import jsonify
from core.country import Country
from core.exceptions import MissingParameterValue


async def process_division_request(country: str):

    if country is None:
        raise MissingParameterValue('country')

    country_obj = Country(country)
    div_levels = country_obj.get_div_levels()

    return jsonify(
        {
            'status': 'success',
            'divisions': div_levels
        }
    )


