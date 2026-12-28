from pandas import DataFrame
import time
from core.printcol import printcol
from core.groups import Groups
import pandas as pd


class Flagging:
    @staticmethod
    def flag(cursor: any, df_values: DataFrame):
        """Apply the auto-validation rules to `df_values`, in place.

        The repeat rule also needs the stored values around the imported ones, so the
        rules run on a copy with those added (`checked`), and the result is read back by
        row index. Stored values are only context: they are never changed here.
        """
        bench = time.perf_counter()
        ids = df_values.sampling_point_id.unique()
        series = Flagging.__autovalidated_series__(cursor, tuple(ids))

        # Skip if no autovalidated series configured
        if len(series) == 0:
            printcol(f"- Flagging took {time.perf_counter() - bench} seconds (no autovalidated series)")
            return

        # Find, if any, repeating value from db before and after first, last and gaps
        checked = Flagging.__add_edge_values_from_db_if_any(cursor, df_values, series)
        before = checked["observationvalidity_id"].copy()

        for serie in series:
            rows = checked[checked.sampling_point_id == serie["sampling_point_id"]]

            # A run of equal values ends at another value or at a gap. A gap is more than
            # an hour, or more than one step of a slower series: with a fixed hour every
            # value of a daily series was a run of its own and never a repeat.
            gap = max(3600, serie["timestep"] or 0)
            new_run = (rows.value != rows.value.shift()) | (rows.to_time.diff().dt.total_seconds() > gap)
            run_length = rows.value.groupby(new_run.cumsum()).transform("size")

            may_flag = (rows.observationverification_id > 1) & (rows.observationvalidity_id > 0)
            bad = (rows.value > serie["max"]) | (rows.value < serie["min"]) | (run_length > serie["rep"])
            checked.loc[rows.index[may_flag & bad], "observationvalidity_id"] = -1

        # `checked` holds every imported row under its own index, plus the stored ones.
        flagged = checked.index[checked["observationvalidity_id"] != before].intersection(df_values.index)
        df_values.loc[flagged, "observationvalidity_id"] = -1
        Flagging.__propagate_group_flags(cursor, df_values, flagged)

        printcol(f"- Flagging took {time.perf_counter() - bench} seconds")

    @staticmethod
    def __propagate_group_flags(cursor, df_values: DataFrame, flagged):
        """
        Copy the flags just set to the group members in the same import batch, at the same
        timestamps (in-memory only). Matches LK behaviour: no DB update for partners not in
        the current import.

        Only the flags: copying every validity, one member after the other, let the first
        member's valid value undo a flag on the second.
        """
        rows = df_values.loc[flagged, ["sampling_point_id", "from_time"]]
        for sp_id, times in rows.groupby("sampling_point_id").from_time:
            members = Groups.get_members(cursor, sp_id)
            if members:
                same_time = df_values.sampling_point_id.isin(members) & df_values.from_time.isin(times)
                df_values.loc[same_time, "observationvalidity_id"] = -1

    @staticmethod
    def __autovalidated_series__(cursor: any, sampling_point_ids):
        sql = """
            select distinct v.min, v.max,v.rep, p.id as sampling_point_id, t.timestep
            from autovalidated_series v, sampling_points p, eea_times t
            where v.pollutant_id = p.pollutant_id
            and p.time_resolution_id = t.id
            and p.id in %(ids)s
            and v.enabled = true
        """
        cursor.execute(sql, {"ids": sampling_point_ids})
        return cursor.fetchall()

    @staticmethod
    def __get_value_from_db__(cursor: any, sampling_point_id, from_time, value):
        sql = """
            select o.sampling_point_id, o.from_time, o.to_time, o.value, o.observationverification_id, o.observationvalidity_id, o.import_value, o.scaled_value
            from observations o
            where o.sampling_point_id = %(id)s
            and o.from_time = %(from_time)s
            and o.value = %(value)s
        """
        cursor.execute(sql, {"id": sampling_point_id, "from_time": from_time, "value": float(value)})
        row = cursor.fetchone()
        if row is not None:
            row["from_time"] = pd.to_datetime(row["from_time"])
            row["to_time"] = pd.to_datetime(row["to_time"])
        return row

    @staticmethod
    def __add_edge_values_from_db_if_any(cursor: any, df_values: DataFrame, series: list):
        # Convert categorical columns to regular types to avoid sorting issues
        for col in df_values.columns:
            if df_values[col].dtype.name == 'category':
                df_values[col] = df_values[col].astype(str)
        
        df_values.sort_values(by=['sampling_point_id', 'from_time'], inplace=True)
        edge_values = []
        for serie in series:
            df_serie = df_values[(df_values.sampling_point_id == serie["sampling_point_id"])]
            if df_serie.empty:
                continue
            # Find repeating values before the first value and after the last value
            first = df_serie[["value", "from_time", "to_time"]].iloc[0]
            last = df_serie[["value", "from_time", "to_time"]].iloc[-1]
            edge_values = edge_values + Flagging.__find_before_and_after_db_values(cursor, serie["sampling_point_id"], serie["rep"], serie["timestep"], first, last)

            # Find repeating values before and after gaps
            gaps = df_serie[(df_serie.from_time.diff().dt.total_seconds().fillna(0) > serie["timestep"])].index
            for i in gaps:
                first = df_serie[["value", "from_time", "to_time"]].loc[i]
                edge_values = edge_values + Flagging.__find_previous_db_values__(cursor, serie["sampling_point_id"], first.value, first.from_time, serie["rep"], serie["timestep"])

        if len(edge_values) > 0:
            df_edge_values = pd.DataFrame(edge_values)
            df_edge_values["from_time"] = pd.to_datetime(df_edge_values["from_time"])
            df_edge_values["to_time"] = pd.to_datetime(df_edge_values["to_time"])
            # A stored value the file also has is replaced by the file's: drop it. Compared
            # as whole keys, or another series' row at the same hour would drop it too.
            key = ["sampling_point_id", "from_time", "to_time"]
            df_edge_values = df_edge_values.drop_duplicates(key)
            imported = pd.MultiIndex.from_frame(df_values[key])
            df_edge_values = df_edge_values[~pd.MultiIndex.from_frame(df_edge_values[key]).isin(imported)]
            if not df_edge_values.empty:
                # The imported rows keep their index (flag() reads the result back by it).
                first = df_values.index.max() + 1
                df_edge_values.index = range(first, first + len(df_edge_values))
                for col in ("value", "import_value", "scaled_value"):
                    df_edge_values[col] = pd.to_numeric(df_edge_values[col])
                df_values = pd.concat([df_values, df_edge_values], axis=0)
                df_values.sort_values(by=["sampling_point_id", "from_time"], inplace=True)

        return df_values

    @staticmethod
    def __find_before_and_after_db_values(cursor: any, sampling_point_id, rep, timestep, first, last):
        # first
        from_time = first.from_time
        value = first.value
        values_first = Flagging.__find_previous_db_values__(cursor, sampling_point_id, value, from_time, rep, timestep)

        # last
        from_time = last.from_time
        value = last.value
        values_last = Flagging.__find_next_db_values__(cursor, sampling_point_id, value, from_time, rep, timestep)

        return values_first + values_last

    @staticmethod
    def __find_previous_db_values__(cursor: any, sampling_point_id, value, from_time, rep, timestep):
        edge_values = []
        stop = False
        iterations = 0
        while not stop:
            from_time = from_time - pd.Timedelta(seconds=timestep)
            obs = Flagging.__get_value_from_db__(cursor, sampling_point_id, from_time, value)
            if obs is None:
                stop = True
            else:
                edge_values.append(obs)
                iterations += 1
                if iterations > rep:
                    stop = True
        return edge_values

    @staticmethod
    def __find_next_db_values__(cursor: any, sampling_point_id, value, from_time, rep, timestep=3600):
        edge_values = []
        stop = False
        iterations = 0
        while not stop:
            from_time = from_time + pd.Timedelta(seconds=timestep)
            obs = Flagging.__get_value_from_db__(cursor, sampling_point_id, from_time, value)
            if obs is None:
                stop = True
            else:
                edge_values.append(obs)
                iterations += 1
                if iterations > rep:
                    stop = True
        return edge_values
