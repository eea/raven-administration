# Up-to-date data (UTD, formerly E2a)

Lets EEA (or anyone with the rights) fetch every measurement written or changed since their last request.  
The response is the AQR3 `ObservationMeasurementResult` CSV, the same columns and formatting as the yearly Reportnet3 export, so one parser handles both.

## Group & User

Create a Group with `Exporting` and `All networks` enabled, and a User in that Group.

## Token

```yaml
POST api/auth/signin
BODY {"username":"username", "password":"password"}
```

The response is `{"token": "<MY_TOKEN>"}`. Tokens expire (1 hour by default), so sign in at the start of each poll.

## Fetch changes

```yaml
GET api/dataflow/utd?last_request=<DATETIME>
Authorization: Bearer <MY_TOKEN>
Accept-Encoding: gzip        # optional, recommended
```

- `last_request` is ISO 8601. Include the offset, e.g. `2026-12-02T09:00:00Z` or `2026-12-02T10:00:00+01:00`.
- URL-encode a `+` offset as `%2B` (`last_request=2026-12-02T10:00:00%2B01:00`), otherwise it arrives as a space and the call fails with 400. Using `Z` (UTC) avoids this.
- A missing or invalid `last_request` gives 400 with the reason, a missing or expired token 401, and a user without `Exporting` 403.
- Rows are returned when their data changed after `last_request`: new values, and changes to the value, scaled value or validity (re-imports, scaling, Validate). Verification, accreditation and other updates that leave the data as it was are not sent. A typical poll uses the time of the previous poll.
- `ResultTime` is when the row's data last changed, in the reporting time zone.
- With no changes the response is the header row only.

```
"CountryCode","AssessmentMethodId","Start","PollutantId","End","Value","Unit","Validity","Verification","DataCapture","TimeResolution","ResultTime"
"MT","SPO-MT00008_00005_100","2026-05-01 00:00:00+01:00","5","2026-05-01 01:00:00+01:00","28.66","µg/m3","1","3","","hour","2026-11-19 17:51:36+01:00"
```

Only sampling points that the yearly export reports are included (reported to EEA, with an EEA pollutant and a station EoI code).
