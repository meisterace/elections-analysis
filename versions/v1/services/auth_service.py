from flask import request, jsonify
from flask_jwt_extended import create_access_token

from core.exceptions import MissingParameterValue
from utils.auth_util import generate_pass_key


async def process_access_token_request():
    secrete = request.args.get("secrete")

    if not secrete:
        raise MissingParameterValue('secrete')

    if secrete != 'afewgoodmen':
        return jsonify(
            {
                'status': 'failed',
                'msg': 'wrong secrete'
            }
        ), 403

    return jsonify(
        {
            'status': 'success',
            'token': create_access_token(identity="finder_app"),
        }
    ), 200


async def process_pass_key_request():
    secrete = request.args.get('secrete')

    if not secrete:
        raise MissingParameterValue('secrete')

    if secrete != 'afewgoodmen':
        return jsonify(
            {
                'status': 'failed',
                'error': 'wrong secrete'
            }
        ), 403

    iden = request.args.get('iden', '')
    length = int(request.args.get('length', 6))
    return jsonify(
        {
            'status': 'success',
            'pass_key': generate_pass_key(length=length, iden=iden)
        }
    ), 200
