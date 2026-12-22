"""Update Raven from the web page: a thin proxy to the opt-in updater container.

The updater (updater/updater.py, compose profile "updater") does the work; it is
reachable only on the compose network and only with UPDATER_TOKEN, which never
leaves the server. Where there is no updater -- NILU's Kubernetes, a Windows/IIS
install, a compose install that has not enabled it -- status says so and the client
shows the manual upgrade commands instead of an Update button.

Same claims as the Plugin Manager: Management and All networks.
"""
import os

import requests
from flask import Blueprint, jsonify, request
from core.jwt_ext_custom import jwt_required_with_management_claim, jwt_required_with_allnetworks_claim

update_endpoint = Blueprint('update', __name__)


def _updater():
    url = (os.environ.get('UPDATER_URL') or '').rstrip('/')
    token = os.environ.get('UPDATER_TOKEN') or ''
    return url, {'X-Updater-Token': token} if token else None


@update_endpoint.route('/api/misc/update/status', methods=['GET'])
@jwt_required_with_management_claim()
@jwt_required_with_allnetworks_claim()
def update_status():
    url, headers = _updater()
    if not url or not headers:
        return jsonify({'available': False, 'reason': 'The updater is not configured on this server.'})
    try:
        r = requests.get(f'{url}/status', headers=headers, timeout=3)
    except requests.RequestException:
        return jsonify({'available': False, 'reason': 'The updater is not running on this server.'})
    if r.status_code != 200:
        return jsonify({'available': False, 'reason': f'The updater refused the request ({r.status_code}): '
                                                     'check that UPDATER_TOKEN is the same for api and updater.'})
    return jsonify({'available': True, **r.json()})


@update_endpoint.route('/api/misc/update', methods=['POST'])
@jwt_required_with_management_claim()
@jwt_required_with_allnetworks_claim()
def update_start():
    url, headers = _updater()
    if not url or not headers:
        return jsonify({'msg': 'The updater is not configured on this server.'}), 400
    tag = str((request.get_json(silent=True) or {}).get('tag') or '')
    try:
        r = requests.post(f'{url}/update', json={'tag': tag}, headers=headers, timeout=10)
    except requests.RequestException:
        return jsonify({'msg': 'The updater is not running on this server.'}), 503
    return jsonify(r.json()), r.status_code
