from flask import jsonify
from core.exceptions import MissingParameterValue
from utils.util import get_country_config


async def process_config_request(country: str):

    if country is None:
        raise MissingParameterValue('country')

    config = get_country_config(country)

    return jsonify(
        {
            'status': 'success',
            'config': config
        }
    )