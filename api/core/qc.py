from core.groups import Groups


def apply_validity(cursor, ids, flag: int, sampling_point_id: str) -> dict:
    """
    Set observationvalidity_id on observations of one sampling point and propagate the
    flag to the other members of its group at the same from_times.

    Shared by core Validate (/api/qualitycontrol/validate/flag) and plugins that apply a
    validity on the user's behalf (e.g. ai-flags accepting a suggestion), so both behave
    the same way. The caller must check access to sampling_point_id and call
    set_log_context() on the same cursor first.

    Verified rows (verification 1) are locked by the raven_observations_check_verification
    trigger, so they are skipped rather than failing the whole statement.

    Returns {"updated": n, "skipped_verified": n, "from_times": tuple}.
    """
    params = {"flag": flag, "ids_tuple": tuple(ids), "sampling_point_id": sampling_point_id}
    # The sampling point condition keeps ids inside the series the caller checked access for.
    cursor.execute("""
        update observations
        set observationvalidity_id = %(flag)s
        where id in %(ids_tuple)s
          and sampling_point_id = %(sampling_point_id)s
          and observationverification_id <> 1
        returning from_time
    """, params)
    updated_rows = cursor.fetchall()
    from_times = tuple({row["from_time"] for row in updated_rows})
    cursor.execute("""
        select count(*) as n from observations
        where id in %(ids_tuple)s
          and sampling_point_id = %(sampling_point_id)s
          and observationverification_id = 1
    """, params)
    skipped = cursor.fetchone()["n"]

    if from_times:
        for member_id in Groups.get_members(cursor, sampling_point_id):
            cursor.execute("""
                UPDATE observations SET observationvalidity_id = %(flag)s
                WHERE sampling_point_id = %(sp_id)s AND from_time IN %(from_times)s
                  AND observationverification_id <> 1
            """, {"flag": flag, "sp_id": member_id, "from_times": from_times})

    return {"updated": len(updated_rows), "skipped_verified": skipped, "from_times": from_times}
