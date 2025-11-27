from flask import request, jsonify, Blueprint

from versions.v1.services.stations_service import patch_stations

webhook_bp = Blueprint('webhooks', __name__)


@webhook_bp.route('/monday', methods=['POST', 'GET'])
async def status_changed():
    data = request.get_json()

    if 'challenge' in data:
        return jsonify({'challenge': data['challenge']})

    column_title = data.get('event', {}).get('columnTitle', None)
    if column_title != 'Status':
        return jsonify({'status': 'ok'})

    new_status = data.get('event', {}).get('value', {}).get('label', {}).get('text', None)
    pulse_name = data.get('event', {}).get('pulseName', None)
    pulse_id = data.get('event', {}).get('pulseId', None)

    if pulse_name is not None:
        print(f'Pulse Id: {pulse_id} Pulse Name: {pulse_name} New Status: {new_status}')

        item_to_update = [{'id': pulse_name, 'status': new_status}]
        print(item_to_update)
        print(patch_stations("log", item_to_update))

    return jsonify({'status': 'ok'})

