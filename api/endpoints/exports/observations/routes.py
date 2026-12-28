from flask import Blueprint, request
from core.jwt_ext_custom import jwt_required_with_data_claim
from endpoints.exports.observations.models import ObservationModel
from core.query import Q
from core.data.mean import Mean, MeanType
from core.streaming import csv_response

export_observations_endpoint = Blueprint('export_observations', __name__)

# Key in the row: column in the file.
SERIES = {"network": "network", "station": "station", "component": "pollutant", "unit": "unit"}
EQUIPMENT = {"equipment": "equipment", "equipment_identifier": "equipment_identifier"}
OBSERVATIONS = {**SERIES, "timestep": "timestep", **EQUIPMENT, "datetime_begin": "fromtime",
                "datetime": "totime", "actual_value": "value", "valid": "valid"}
MEANS = {**SERIES, "meantype_string": "timestep", **EQUIPMENT, "datetime": "datetime",
         "actual_value": "value", "coverage": "coverage", "valid": "valid"}


@export_observations_endpoint.route('/api/exports/observations', methods=['POST'])
@jwt_required_with_data_claim()
def historical():
    m = ObservationModel(**request.json)
    sampling_point_ids = Q.sampling_point_ids_by_networks_access(m.sampling_point_ids)
    meantype = MeanType(m.meantype)
    rows = Mean.Stream(meantype, sampling_point_ids, m.from_dt, m.to_dt, m.coverage, 3, 3, sort=True)
    columns = OBSERVATIONS if meantype in (MeanType.Raw, MeanType.Original) else MEANS
    return csv_response(rows, columns, "observations.csv")
