from enum import IntEnum
from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from pydantic import parse_obj_as
from typing import List

from core import series_metadata as smeta
from core.database import CursorFromPool, NamedCursorFromPool


# class MeanValue(BaseModel):
#     sp_id: str
#     oc_id: str
#     datetime: datetime
#     value: Optional[float]
#     coverage: int
#     count: int
#     meantype: int
#     est_value: Optional[float]
#     station: Optional[str]
#     component: Optional[str]
#     unit: Optional[str]
#     timestep: Optional[str]
#     lng: Optional[float]
#     lat: Optional[float]

#     def __getitem__(self, key):
#         return super().__getattribute__(key)


# class MeanValues(BaseModel):
#     meanvalues: list[MeanValue]


class MeanType(IntEnum):
    Original = 0,
    Hour = 1,
    Day = 2,
    MovingEightHour = 3,
    Year = 4,
    MovingDay = 5,
    MovingEightHourMax = 6,
    Month = 7,
    WinterYear = 8,
    Aot40Vegetation = 9,
    Aot40ForestProtection = 10,
    WinterSeason = 11,
    SummerYear = 12,
    Period = 999,
    Raw = 1000


class Mean:
    def __init__(self, sql, params):
        self.Sql = sql
        self.Params = params

    Sql = None
    Params = None

    @staticmethod
    def __query__(meanType: MeanType):
        if meanType == MeanType.Original:
            return Mean.Original()
        elif meanType == MeanType.Hour:
            return Mean.Hour()
        elif meanType == MeanType.Day:
            return Mean.Day()
        elif meanType == MeanType.MovingEightHour:
            return Mean.MovingEightHour()
        elif meanType == MeanType.Year:
            return Mean.Year()
        elif meanType == MeanType.MovingDay:
            return Mean.MovingDay()
        elif meanType == MeanType.MovingEightHourMax:
            return Mean.MovingEightHourMax()
        elif meanType == MeanType.Month:
            return Mean.Month()
        elif meanType == MeanType.WinterYear:
            return Mean.WinterYear()
        elif meanType == MeanType.Aot40Vegetation:
            return Mean.Aot40Vegetation()
        elif meanType == MeanType.Aot40ForestProtection:
            return Mean.Aot40ForestProtection()
        elif meanType == MeanType.WinterSeason:
            return Mean.WinterSeason()
        elif meanType == MeanType.SummerYear:
            return Mean.SummerYear()
        elif meanType == MeanType.Period:
            return Mean.Period()
        elif meanType == MeanType.Raw:
            return Mean.Raw()
        else:
            raise Exception("Meantype not found")

    @staticmethod
    def Aggregate(cursor: any, meanType: MeanType, ids: tuple, fromTime: str, toTime: str, coverage: int = 75, verificationFlag: int = 3, fraction: int = 10, addMetadata: bool = False, useInvalidValues: bool = False, pluginMetadata: bool = False):
        params = {"ids": ids, "fromTime": fromTime, "toTime": toTime, "verificationFlag": verificationFlag, "coverage": coverage, "fraction": fraction, "useInvalidValues": useInvalidValues}

        m = Mean(Mean.__query__(meanType), params)
        cursor.execute(m.Sql, m.Params)
        rows = cursor.fetchall()

        series = Mean.__series__(ids, cursor, pluginMetadata) if addMetadata else None
        for r in rows:
            Mean.__complete__(r, meanType, coverage, series)
        return rows

    @staticmethod
    def Stream(meanType: MeanType, ids: tuple, fromTime: str, toTime: str, coverage: int = 75, verificationFlag: int = 3, fraction: int = 10, pluginMetadata: bool = False, sort: bool = False):
        """The rows of Aggregate() with metadata, one at a time, for results of any size.

        sort: by sampling point, then time. Otherwise the order is Aggregate()'s.
        """
        if not ids:
            return
        with CursorFromPool() as cursor:
            series = Mean.__series__(ids, cursor, pluginMetadata)
        params = {"ids": ids, "fromTime": fromTime, "toTime": toTime, "verificationFlag": verificationFlag, "coverage": coverage, "fraction": fraction, "useInvalidValues": False}
        sql = Mean.__query__(meanType)
        if sort:
            sql = f'SELECT * FROM ({sql}) q ORDER BY sampling_point_id COLLATE "C", datetime'
        with NamedCursorFromPool("mean_values", all_rows=True) as cursor:
            cursor.execute(sql, params)
            for r in cursor:
                yield Mean.__complete__(r, meanType, coverage, series)

    @staticmethod
    def __series__(ids, cursor, pluginMetadata):
        return {t["sampling_point_id"]: t for t in Mean.GetTimeseries(ids, cursor, pluginMetadata)}

    @staticmethod
    def __complete__(row, meanType, coverage, series):
        if meanType in (MeanType.Raw, MeanType.Original):
            row["valid"] = (row.get("observationvalidity_id") or 0) > 0
        else:
            row["valid"] = (row.get("coverage") or 0) >= coverage
        if series is not None:
            row.update(series[row["sampling_point_id"]])
        return row

    @staticmethod
    def GetTimeseries(ids: tuple, cursor: any, pluginMetadata: bool = False):
        """
        Series metadata for the rows Aggregate() returns.

        pluginMetadata fills component / unit / timestep from plugin tables where the
        series has no EEA vocabulary term (see core/series_metadata.py). Opt-in, and
        deliberately off by default: these same rows feed the observations CSV export
        and the eight attainment directives, and core/eea/generate_attainment/
        directives/tv.py groups by ["sampling_point_id", "unit", ...]. pandas groupby
        drops rows whose key is NaN, so turning a NULL unit into 'm/s' would quietly
        pull previously-excluded series into an attainment result. Only the dashboard and
        Historical data, which need the name and unit for their legends and chart axes,
        ask for it.
        """
        component = "COALESCE(NULLIF(po.notation, ''), po.label)"
        timestep = 'ti.notation'
        unit = 'con.notation'
        plugin_joins = ''
        if pluginMetadata:
            component = smeta.expr('pollutant', "NULLIF(po.notation, '')", 'po.label')
            timestep = smeta.expr('timestep', 'ti.notation')
            unit = smeta.expr('unit', 'con.notation')
            plugin_joins = smeta.joins('spo')

        sql = f"""
            SELECT spo.id "sampling_point_id", sta.name "station", {component} "component", {timestep} "timestep", {unit} "unit", sta.longitude "lng", sta.latitude "lat",
                   net.name "network", lp.equipment, lp.equipment_identifier
            FROM stations sta
            JOIN sampling_points spo ON sta.id = spo.station_id
            -- LEFT: pollutant_id / time_resolution_id / unit_id are all nullable since
            -- migration 012. Inner joins here excluded the series from its own export.
            LEFT JOIN eea_pollutants po ON spo.pollutant_id = po.id
            LEFT JOIN eea_times ti ON spo.time_resolution_id = ti.id
            LEFT JOIN eea_concentrations con ON spo.unit_id = con.id
            JOIN networks net ON sta.network_id = net.id
            LEFT JOIN (
                SELECT DISTINCT ON (pr.sampling_point_id)
                    pr.sampling_point_id,
                    COALESCE(NULLIF(me.notation, ''), me.label) as equipment,
                    pr.equipment_identifier
                FROM processes pr
                LEFT JOIN eea_measurementequipments me ON pr.equipment_id = me.id
                ORDER BY pr.sampling_point_id, pr.process_activity_begin DESC
            ) lp ON lp.sampling_point_id = spo.id
            {plugin_joins}
            WHERE spo.id IN %(ids)s
        """
        cursor.execute(sql, {"ids": ids})
        return cursor.fetchall()

    ##########
    ## SQLS ##
    ##########

    @staticmethod
    def Raw():
        sql = """
            SELECT
                to_char (o.to_time, 'YYYY-MM-DD HH24:MI:SS') as "datetime", 
                to_char (o.from_time, 'YYYY-MM-DD HH24:MI:SS') as "datetime_begin",
                CASE
                    WHEN o.observationverification_id <= %(verificationFlag)s AND (o.observationvalidity_id in (1,2,3,4) or %(useInvalidValues)s) AND (o.import_value != -9900)
                    THEN  ROUND(o.import_value,%(fraction)s)::double PRECISION
                    ELSE NULL
                END as "value",
                ROUND(o.import_value,%(fraction)s)::double PRECISION as "actual_value",
                100 as "coverage",                   
                1 as "cnt",                 
                o.sampling_point_id as "sampling_point_id",   
                o.observationvalidity_id as "observationvalidity_id",
                1000 "meantype",
                'raw' as "meantype_string"
            FROM
                observations o
            WHERE 1=1
            AND o.from_time >= %(fromTime)s
            AND o.from_time < %(toTime)s
            AND  o.sampling_point_id IN %(ids)s
        """
        return sql

    @staticmethod
    def Original():
        sql = """
            SELECT
                to_char (o.to_time, 'YYYY-MM-DD HH24:MI:SS') as "datetime", 
                to_char (o.from_time, 'YYYY-MM-DD HH24:MI:SS') as "datetime_begin",
                CASE
                    WHEN o.observationverification_id <= %(verificationFlag)s AND (o.observationvalidity_id in (1,2,3,4) or %(useInvalidValues)s) AND (o.value != -9900)
                    THEN  ROUND(o.value,%(fraction)s)::double PRECISION
                    ELSE NULL
                END as "value",
                ROUND(o.value,%(fraction)s)::double PRECISION as "actual_value",
                100 as "coverage",                   
                1 as "cnt",                 
                o.sampling_point_id as "sampling_point_id",   
                o.observationvalidity_id as "observationvalidity_id",
                0 "meantype",
                'original' as "meantype_string"
            FROM
                observations o
            WHERE 1=1
            AND o.from_time >= %(fromTime)s
            AND o.from_time < %(toTime)s
            AND  o.sampling_point_id IN %(ids)s
        """
        return sql

    @staticmethod
    def Hour():
        sql = """
            WITH timevalues as 
            (
                SELECT 
                    o.from_time, o.to_time, o.sampling_point_id,
                    CASE 
                        WHEN o.observationverification_id <= %(verificationFlag)s AND (o.observationvalidity_id in (1,2,3,4) or %(useInvalidValues)s) AND (o.value != -9900) THEN  o.value
                        ELSE NULL 
                    END val
                FROM
                    observations o 
                WHERE 1=1 
                AND o.from_time >= %(fromTime)s
                AND o.from_time < %(toTime)s
                AND o.sampling_point_id IN %(ids)s
            )
            SELECT 
                to_char (DATETIME + interval '1' HOUR, 'YYYY-MM-DD HH24:MI:SS') as "datetime",
                CASE 
                    WHEN ROUND(cnt/(3600/TM.timestep::float)*100) >= %(coverage)s THEN ROUND(val,%(fraction)s)::double PRECISION
                    ELSE NULL 
                END "value",
                ROUND(val,%(fraction)s)::double PRECISION "actual_value",
                ROUND(cnt/(3600/TM.timestep::float)*100) "coverage",
                CNT "cnt",
                SP.ID "sampling_point_id",
                1 "meantype",
                'hour' as "meantype_string"                    
            FROM
            (
                SELECT 
                    DATE_TRUNC('hour',TE.from_time) DATETIME, 
                    AVG(TE.val) val,
                    COUNT(TE.val) cnt,
                    TE.sampling_point_id
                FROM
                    TIMEVALUES TE
                WHERE 1=1                        
                GROUP BY TE.sampling_point_id, DATE_TRUNC('hour',TE.from_time)
                ORDER BY TE.sampling_point_id, DATE_TRUNC('hour',TE.from_time)
            ) C,
            sampling_points SP,  eea_times TM
            WHERE C.sampling_point_id = SP.id
            AND SP.time_resolution_id = TM.id  
        """
        return sql

    @staticmethod
    def Day():
        sql = """
            WITH timevalues as 
            (
                SELECT 
                    o.from_time, o.to_time, o.sampling_point_id,
                    CASE 
                        WHEN o.observationverification_id <= %(verificationFlag)s AND (o.observationvalidity_id in (1,2,3,4) or %(useInvalidValues)s) AND (o.value != -9900) THEN  o.value
                        ELSE NULL 
                    END val
                FROM
                    observations o 
                WHERE 1=1 
                AND o.from_time >= %(fromTime)s
                AND o.from_time < %(toTime)s
                AND o.sampling_point_id IN %(ids)s
            )
            SELECT 
                to_char (DateTime, 'YYYY-MM-DD HH24:MI:SS') as "datetime",
                CASE 
                    WHEN ROUND(cnt/(86400/TM.timestep::float)*100) >= %(coverage)s THEN ROUND(val,%(fraction)s)::double PRECISION
                    ELSE NULL 
                END "value",
                ROUND(val,%(fraction)s)::double PRECISION "actual_value",
                ROUND(cnt/(86400/TM.timestep::float)*100) "coverage",
                CNT "cnt",
                SP.ID "sampling_point_id",
                2 "meantype",
                'day' as "meantype_string"                      
            FROM
            (
                SELECT 
                    DATE_TRUNC('day',TE.from_time) DATETIME, 
                    AVG(TE.val) val,
                    COUNT(TE.val) cnt,
                    TE.sampling_point_id
                FROM
                    TIMEVALUES TE
                WHERE 1=1
                GROUP BY TE.sampling_point_id, DATE_TRUNC('day',TE.from_time)
                ORDER BY TE.sampling_point_id, DATE_TRUNC('day',TE.from_time)
            ) C,
            sampling_points SP, eea_times TM
            WHERE C.sampling_point_id = SP.id
            AND SP.time_resolution_id = TM.id
        """
        return sql

    @staticmethod
    def MovingEightHour():
        sql = """
            WITH timevalues as 
            (
                SELECT 
                    o.from_time, o.to_time, o.sampling_point_id,
                    CASE 
                        WHEN o.observationverification_id <= %(verificationFlag)s AND (o.observationvalidity_id in (1,2,3,4) or %(useInvalidValues)s) AND (o.value != -9900) THEN  o.value
                        ELSE NULL 
                    END val
                FROM
                    observations o 
                WHERE 1=1  
                AND o.from_time >= %(fromTime)s::timestamp - interval '7' hour
                AND o.from_time < %(toTime)s
                AND o.sampling_point_id IN %(ids)s
            )
            SELECT             
                to_char (C.DATETIME + interval '1' HOUR, 'YYYY-MM-DD HH24:MI:SS') as "datetime",
                CASE 
                    WHEN ROUND(cnt/(28800/TM.timestep::float)*100) >= %(coverage)s THEN ROUND(val,%(fraction)s)::double PRECISION
                    ELSE NULL 
                END "value",
                ROUND(val,%(fraction)s)::double PRECISION "actual_value",
                ROUND(cnt/(28800/TM.timestep::float)*100) "coverage",
                CNT "cnt",
                SP.ID "sampling_point_id",
                3 "meantype",
                'moving 8 hour' as "meantype_string"     
            FROM
            (
                SELECT 
                    A.from_time DATETIME, 
                    AVG(A.val) OVER (partition by A.sampling_point_id ORDER BY A.from_time RANGE BETWEEN '7 hour' PRECEDING AND current row) val,
                    COUNT(A.val) OVER (partition by A.sampling_point_id ORDER BY A.from_time RANGE BETWEEN '7 hour' PRECEDING AND current row) cnt,
                    A.sampling_point_id
                FROM TIMEVALUES A
            ) C,
            sampling_points SP, eea_times TM
            WHERE C.sampling_point_id = SP.id
            AND SP.time_resolution_id = TM.id
            AND C.DATETIME >= %(fromTime)s
            ORDER BY SP.id,C.DATETIME
        """
        return sql

    @staticmethod
    def Year():
        sql = """
            WITH timevalues as 
            (
                    SELECT 
                        o.from_time, o.to_time, o.sampling_point_id,
                        CASE 
                            WHEN o.observationverification_id <= %(verificationFlag)s AND (o.observationvalidity_id in (1,2,3,4) or %(useInvalidValues)s)  AND (o.value != -9900) THEN  o.value
                            ELSE NULL 
                        END val
                    FROM
                        observations o 
                    WHERE 1=1 
                    AND o.from_time >= %(fromTime)s
                    AND o.from_time < %(toTime)s
                    AND o.sampling_point_id IN %(ids)s
            )
            SELECT 
                to_char (DateTime, 'YYYY-MM-DD HH24:MI:SS') as "datetime",
                CASE 
                    WHEN ROUND(cnt*TM.timestep / ((extract(days from(DateTime + interval '12 month') - DateTime))*86400)::float*100) >= %(coverage)s THEN ROUND(val,%(fraction)s)::double PRECISION                        
                    ELSE NULL 
                END "value",
                ROUND(val,%(fraction)s)::double PRECISION "actual_value",
                CASE TM.timestep
                    WHEN 31536000 THEN 
                        CASE cnt 
                            WHEN 0 THEN 0 ELSE 100 
                        END 
                    ELSE ROUND(cnt*TM.timestep / ((extract(days from(DateTime + interval '12 month') - DateTime))*86400)::float*100) 
                END "coverage",
                CNT "cnt",
                SP.ID "sampling_point_id",
                4 "meantype",
                'year' as "meantype_string"                      
            FROM
            (
                SELECT 
                    DATE_TRUNC('year',TE.from_time) DATETIME, 
                    AVG(TE.val) val,
                    COUNT(TE.val) cnt,
                    TE.sampling_point_id
                FROM
                    TIMEVALUES TE
                WHERE 1=1
                GROUP BY TE.sampling_point_id, DATE_TRUNC('year',TE.from_time)
                ORDER BY TE.sampling_point_id, DATE_TRUNC('year',TE.from_time)
            ) C,
            sampling_points SP, eea_times TM
            WHERE C.sampling_point_id = SP.id
            AND SP.time_resolution_id = TM.id
        """
        return sql

    @staticmethod
    def MovingEightHourMax():
        sql = """
            WITH timevalues as 
            (
                SELECT 
                    o.from_time, o.to_time, o.sampling_point_id,
                    CASE 
                        WHEN o.observationverification_id <= %(verificationFlag)s AND (o.observationvalidity_id in (1,2,3,4) or %(useInvalidValues)s) AND (o.value != -9900) THEN  o.value
                        ELSE NULL 
                    END val
                FROM
                    observations o 
                WHERE 1=1 
                AND o.from_time >= %(fromTime)s::timestamp - interval '7' hour
                AND o.from_time < %(toTime)s
                AND o.sampling_point_id  IN %(ids)s
            )
            SELECT            
                to_char (DATE_TRUNC('day',B.DATETIME), 'YYYY-MM-DD HH24:MI:SS') as "datetime",
                CASE 
                    WHEN ROUND(COUNT(B.val)/(86400/B.timestep::float)*100) >= %(coverage)s THEN ROUND(MAX(B.val),%(fraction)s)::double PRECISION
                    ELSE NULL 
                END "value",
                ROUND(MAX(B.val),%(fraction)s)::double PRECISION "actual_value",
                ROUND(COUNT(B.val)/(86400/B.timestep::float)*100) "coverage",
                COUNT(B.val) "cnt",
                B.sampling_point_id "sampling_point_id",
                6 "meantype",
                'moving 8 hour max' as "meantype_string"
            FROM
            ( 
                SELECT C.DATETIME, C.cnt, TM.timestep, C.sampling_point_id,
                CASE WHEN C.cnt >= (75*(28800/TM.timestep::float)/100) THEN C.val ELSE NULL END val
                FROM
                (
                    SELECT 
                        A.from_time DATETIME, 
                        AVG(A.val) OVER (partition by A.sampling_point_id ORDER BY A.from_time RANGE BETWEEN '7 hour' PRECEDING AND current row) val,
                        COUNT(A.val) OVER (partition by A.sampling_point_id ORDER BY A.from_time RANGE BETWEEN '7 hour' PRECEDING AND current row) cnt,
                        A.sampling_point_id
                    FROM TIMEVALUES A                   
                ) C,
                sampling_points SP, eea_times TM
                WHERE C.sampling_point_id = SP.id
                AND SP.time_resolution_id = TM.id
                AND C.DATETIME >= %(fromTime)s
            ) B
            GROUP BY DATE_TRUNC('day',B.DATETIME), B.timestep, B.sampling_point_id
            ORDER BY B.sampling_point_id , DATE_TRUNC('day',B.DATETIME)
        """
        return sql

    @staticmethod
    def MovingDay():
        sql = """
            WITH timevalues as 
            (
                SELECT 
                    o.from_time, o.to_time, o.sampling_point_id,
                    CASE 
                        WHEN o.observationverification_id <= %(verificationFlag)s AND (o.observationvalidity_id in (1,2,3,4) or %(useInvalidValues)s) AND (o.value != -9900) THEN  o.value
                        ELSE NULL 
                    END val
                FROM
                    observations o 
                WHERE 1=1 
                AND o.from_time >= %(fromTime)s::timestamp - interval '23' hour
                AND o.from_time < %(toTime)s
                AND o.sampling_point_id IN %(ids)s
            )
            SELECT 
                to_char (DateTime + interval '1' hour, 'YYYY-MM-DD HH24:MI:SS') as "datetime",
                CASE 
                    WHEN ROUND(cnt/(86400/TM.timestep::float)*100) >= %(coverage)s THEN ROUND(val,%(fraction)s)::double PRECISION
                    ELSE NULL 
                END "value",
                ROUND(val,%(fraction)s)::double PRECISION "actual_value",
                ROUND(cnt/(86400/TM.timestep::float)*100) "coverage",
                CNT "cnt",
                SP.ID "sampling_point_id",
                5 "meantype",
                'moving 24 hour' as "meantype_string"                      
            FROM
            (
                SELECT 
                    TE.from_time DATETIME, 
                    AVG(TE.val) OVER (partition by TE.sampling_point_id ORDER BY TE.from_time RANGE BETWEEN '23 hour' PRECEDING AND current row) val,
                    COUNT(TE.val) OVER (partition by TE.sampling_point_id ORDER BY TE.from_time RANGE BETWEEN '23 hour' PRECEDING AND current row) cnt,
                    TE.sampling_point_id
                FROM
                    TIMEVALUES TE
            ) C,
            sampling_points SP, eea_times TM
            WHERE C.sampling_point_id = SP.id
            AND C.DATETIME >= %(fromTime)s
            AND SP.time_resolution_id = TM.id
        """
        return sql

    @staticmethod
    def Month():
        sql = """
            WITH timevalues as 
            (
                SELECT 
                    o.from_time, o.to_time, o.sampling_point_id,
                    CASE 
                        WHEN o.observationverification_id <= %(verificationFlag)s AND (o.observationvalidity_id in (1,2,3,4) or %(useInvalidValues)s)  AND (o.value != -9900) THEN  o.value
                        ELSE NULL 
                    END val
                FROM
                    observations o 
                WHERE 1=1 
                AND o.from_time >= %(fromTime)s
                AND o.from_time < %(toTime)s
                AND o.sampling_point_id IN %(ids)s
            )
            SELECT 
                to_char (DateTime, 'YYYY-MM-DD HH24:MI:SS') as "datetime",
                CASE 
                    WHEN ROUND(cnt/(extract(days from (DateTime + interval '1 MONTH - 1 day'))/(1/(86400/TM.timestep::float)))*100) >= %(coverage)s THEN ROUND(val,%(fraction)s)::double PRECISION
                    ELSE NULL 
                END "value",
                ROUND(val,%(fraction)s)::double PRECISION "actual_value",
                ROUND(cnt/(extract(days from (DateTime + interval '1 MONTH - 1 day'))/(1/(86400/TM.timestep::float)))*100) "coverage",
                CNT "cnt",
                SP.ID "sampling_point_id",
                7 "meantype",
                'month' as "meantype_string"                      
            FROM
            (
                SELECT 
                    DATE_TRUNC('month',TE.from_time) DATETIME, 
                    AVG(TE.val) val,
                    COUNT(TE.val) cnt,
                    TE.sampling_point_id
                FROM
                    TIMEVALUES TE
                WHERE 1=1
                GROUP BY TE.sampling_point_id, DATE_TRUNC('month',TE.from_time)
                ORDER BY TE.sampling_point_id, DATE_TRUNC('month',TE.from_time)
            ) C,
            sampling_points SP,  eea_times TM
            WHERE C.sampling_point_id = SP.id
            AND SP.time_resolution_id = TM.id
        """
        return sql

    @staticmethod
    def WinterYear():
        sql = """
            WITH timevalues as 
            (
                SELECT 
                    o.from_time, o.to_time, o.sampling_point_id,
                    CASE 
                        WHEN o.observationverification_id <= %(verificationFlag)s AND (o.observationvalidity_id in (1,2,3,4) or %(useInvalidValues)s) AND (o.value != -9900) THEN  o.value
                        ELSE NULL 
                    END val
                FROM
                    observations o 
                WHERE 1=1  
                AND o.from_time >= %(fromTime)s
                AND o.from_time < %(toTime)s
                AND o.sampling_point_id IN %(ids)s
                AND to_char(o.from_time, 'MM') IN ( '01','02','03','10','11','12')
            )
            SELECT 
                to_char (DateTime, 'YYYY-MM-DD HH24:MI:SS') as "datetime",
                CASE 
                    WHEN TM.timestep = 31536000 THEN
                        CASE WHEN cnt = 0 THEN NULL ELSE ROUND(val,%(fraction)s)::double PRECISION END
                    ELSE
                        CASE
                            WHEN ROUND(cnt / ((extract(days from ((DateTime + interval '3 MONTH') - DateTime))) / (1 / (86400 / TM.timestep::float)) + ((extract(days from ((DateTime + interval '12 MONTH') - DateTime)))  / (1 / (86400 / TM.timestep::float)) - (extract(days from ((DateTime + interval '9 MONTH') - DateTime))) / (1 / (86400 / TM.timestep::float)))) * 100) >= %(coverage)s THEN ROUND(val,%(fraction)s)::double PRECISION
                            ELSE NULL 
                        END
                END "value",
                ROUND(val,%(fraction)s)::double PRECISION "actual_value",
                CASE TM.timestep WHEN 31536000 THEN 
                    CASE WHEN cnt = 0 THEN 0 ELSE 100 END 
                    ELSE ROUND(cnt / ((extract(days from ((DateTime + interval '3 MONTH') - DateTime))) / (1 / (86400 / TM.timestep::float)) + ((extract(days from ((DateTime + interval '12 MONTH') - DateTime)))  / (1 / (86400 / TM.timestep::float)) - (extract(days from ((DateTime + interval '9 MONTH') - DateTime))) / (1 / (86400 / TM.timestep::float)))) * 100) END "coverage",
                CNT "cnt",
                SP.ID "sampling_point_id",
                8 "meantype",
                'winter year' as "meantype_string"  
            FROM
            (
                SELECT 
                    DATE_TRUNC('year',TE.from_time) DATETIME,
                    AVG(TE.val) val,
                    COUNT(TE.val) cnt,
                    TE.sampling_point_id
                FROM
                        TIMEVALUES TE
                WHERE 1=1
                GROUP BY TE.sampling_point_id, DATE_TRUNC('year',TE.from_time)
                ORDER BY TE.sampling_point_id, DATE_TRUNC('year',TE.from_time)
            ) C,
            sampling_points SP, eea_times TM
            WHERE C.sampling_point_id = SP.id
            AND SP.time_resolution_id = TM.id
        """
        return sql

    @staticmethod
    def Aot40Vegetation():
        return Mean.__aot40__("05,06,07", 1104, 9, "aot40 vegetation")

    @staticmethod
    def Aot40ForestProtection():
        return Mean.__aot40__("04,05,06,07,08,09", 2196, 10, "aot40 forest")

    @staticmethod
    def __aot40__(months, possible_hours, meantype, name):
        """Sum of hourly means above 80, 08-20, scaled to the possible hours of the period.

        2008/50/EC Annex VII A.2: measured AOT40 x possible hours / measured hours. The
        observations_aot40v and _aot40f views use the same rule (migration 048). Series
        with steps longer than an hour have no AOT40.
        """
        months = ",".join(f"'{m}'" for m in months.split(","))
        return f"""
            WITH hourly AS
            (
                SELECT o.sampling_point_id, DATE_TRUNC('hour', o.from_time) datetime, AVG(o.value) val
                FROM observations o
                JOIN sampling_points SP ON SP.id = o.sampling_point_id
                JOIN eea_times TM ON TM.id = SP.time_resolution_id
                WHERE o.from_time >= %(fromTime)s
                AND o.from_time < %(toTime)s
                AND o.sampling_point_id IN %(ids)s
                AND TM.timestep <= 3600
                AND to_char(o.from_time, 'MM') IN ({months})
                AND to_char(o.from_time, 'HH24') BETWEEN '08' AND '19'
                AND o.observationverification_id <= %(verificationFlag)s
                AND (o.observationvalidity_id in (1,2,3,4) or %(useInvalidValues)s)
                AND o.value != -9900
                GROUP BY o.sampling_point_id, DATE_TRUNC('hour', o.from_time), TM.timestep
                HAVING COUNT(*) >= 0.75 * 3600 / TM.timestep
            ),
            yearly AS
            (
                SELECT sampling_point_id, DATE_TRUNC('year', datetime) datetime,
                    SUM(GREATEST(val - 80, 0)) val, COUNT(*) cnt,
                    ROUND(COUNT(*) * 100.0 / {possible_hours}) coverage
                FROM hourly
                GROUP BY sampling_point_id, DATE_TRUNC('year', datetime)
            )
            SELECT
                to_char (datetime, 'YYYY-MM-DD HH24:MI:SS') as "datetime",
                CASE WHEN coverage >= %(coverage)s
                    THEN ROUND(val * {possible_hours} / cnt, %(fraction)s)::double PRECISION END "value",
                ROUND(val, %(fraction)s)::double PRECISION "actual_value",
                coverage::double PRECISION "coverage",
                cnt "cnt",
                sampling_point_id "sampling_point_id",
                {meantype} "meantype",
                '{name}' as "meantype_string"
            FROM yearly
            ORDER BY sampling_point_id, datetime
        """

    @staticmethod
    def WinterSeason():
        sql = """
            WITH timevalues as
            (
                SELECT 
                    CASE EXTRACT(MONTH FROM o.from_time)					
                        WHEN 10 THEN (o.from_time + interval '12 MONTH')
                        WHEN 11 THEN (o.from_time + interval '12 MONTH')
                        WHEN 12 THEN (o.from_time + interval '12 MONTH')
                        ELSE o.from_time
                    END from_time,
                    o.sampling_point_id,
                    CASE 
                        WHEN o.observationverification_id <= %(verificationFlag)s AND (o.observationvalidity_id in (1,2,3,4) or %(useInvalidValues)s)  AND (o.value != -9900) THEN  o.value
                        ELSE NULL 
                    END val
                FROM
                    observations o 
                WHERE 1=1   
                AND o.from_time >= (%(fromTime)s::timestamp - interval '12 MONTH')
                AND o.from_time < %(toTime)s::timestamp
                AND o.sampling_point_id IN %(ids)s
                AND to_char(o.from_time, 'MM') IN ('01','02','03','10','11','12') 
            ),
            timeseries as
            (
                select sp.id  "sampling_point_id", tm.timestep
                from sampling_points SP, eea_times TM
                WHERE SP.time_resolution_id = TM.id
            )
            SELECT
              to_char (DATETIME, 'YYYY-MM-DD HH24:MI:SS') as "datetime",
              CASE 
                  WHEN TS.timestep = 31536000 THEN 
                      CASE WHEN cnt = 0 THEN NULL ELSE ROUND(val,%(fraction)s)::double PRECISION END 
                  ELSE 
                      CASE WHEN ROUND(cnt / ((extract(days from(DateTime + interval '3 month') - DateTime)) / (1 / (86400 / TS.timestep::float)) + ((extract(days from(DateTime + interval '12 month') - DateTime))  / (1 / (86400 / TS.timestep::float)) - (extract(days from(DateTime + interval '9 month') - DateTime)) / (1 / (86400 / TS.timestep::float)))) * 100) >= %(coverage)s THEN ROUND(val,%(fraction)s)::double PRECISION
                      ELSE NULL END 
              END "value",
                ROUND(val,%(fraction)s)::double PRECISION "actual_value",                       
              CASE TS.timestep WHEN 31536000 THEN CASE WHEN cnt = 0 THEN 0 ELSE 100 END ELSE ROUND(cnt / ((extract(days from(DateTime + interval '3 month') - DateTime)) / (1 / (86400 / TS.timestep::float)) + ((extract(days from(DateTime + interval '12 month') - DateTime))  / (1 / (86400 / TS.timestep::float)) - (extract(days from(DateTime + interval '9 month') - DateTime)) / (1 / (86400 / TS.timestep::float)))) * 100) END "coverage",
              cnt "cnt",
              TS.sampling_point_id "sampling_point_id",
              11 "meantype",
                'winter season' as "meantype_string",
                'hour' as "meantype_string"     
            FROM
            (
                SELECT 
                    DATE_TRUNC('year',A.from_time) DATETIME,
                    AVG(A.val) val,
                    COUNT(A.val) cnt,
                    A.sampling_point_id
                FROM TIMEVALUES A
                WHERE EXTRACT(YEAR FROM A.from_time) >= EXTRACT(YEAR FROM %(fromTime)s::timestamp)
                AND EXTRACT(YEAR FROM A.from_time) < EXTRACT(YEAR FROM %(toTime)s::timestamp)
                GROUP BY A.sampling_point_id, DATE_TRUNC('year',A.from_time)
                ORDER BY A.sampling_point_id, DATE_TRUNC('year',A.from_time)
            )  C,
            timeseries TS
            WHERE C.sampling_point_id = TS.sampling_point_id
            ORDER BY TS.sampling_point_id, datetime
        """
        return sql

    @staticmethod
    def SummerYear():
        sql = """
            WITH timevalues as 
            (
                SELECT 
                    o.from_time, o.to_time, o.sampling_point_id,
                    CASE 
                        WHEN o.observationverification_id <= %(verificationFlag)s AND (o.observationvalidity_id in (1,2,3,4) or %(useInvalidValues)s) AND (o.value != -9900) THEN  o.value
                        ELSE NULL 
                    END val
                FROM
                    observations o 
                WHERE 1=1 
                AND o.from_time >= %(fromTime)s
                AND o.from_time < %(toTime)s
                AND o.sampling_point_id IN %(ids)s
                AND to_char(o.from_time, 'MM') IN ('04','05','06','07','08','09')
            )
            SELECT 
                to_char (DateTime, 'YYYY-MM-DD HH24:MI:SS') as "datetime",
                CASE 
                    WHEN TM.timestep = 31536000 THEN
                        CASE WHEN cnt = 0 THEN NULL ELSE ROUND(val,%(fraction)s)::double PRECISION END
                    ELSE
                        CASE
                            WHEN ROUND(cnt / ( (extract(days from ((DateTime + interval '12 MONTH') - DateTime)))  / (1 / (86400 / TM.timestep::float)) -(extract(days from ((DateTime + interval '3 MONTH') - DateTime))) / (1 / (86400 / TM.timestep::float))-((extract(days from ((DateTime + interval '12 MONTH') - DateTime)))  / (1 / (86400 / TM.timestep::float))-(extract(days from ((DateTime + interval '9 MONTH') - DateTime)))  / (1 / (86400 / TM.timestep::float)))) * 100) >= %(coverage)s THEN ROUND(val,%(fraction)s)::double PRECISION
                            ELSE NULL 
                        END
                END "value",
                ROUND(val,%(fraction)s)::double PRECISION "actual_value",
                CASE TM.timestep WHEN 31536000 THEN 
                    CASE WHEN cnt = 0 THEN 0 ELSE 100 END 
                    ELSE ROUND(cnt / ( (extract(days from ((DateTime + interval '12 MONTH') - DateTime)))  / (1 / (86400 / TM.timestep::float)) -(extract(days from ((DateTime + interval '3 MONTH') - DateTime))) / (1 / (86400 / TM.timestep::float))-((extract(days from ((DateTime + interval '12 MONTH') - DateTime)))  / (1 / (86400 / TM.timestep::float))-(extract(days from ((DateTime + interval '9 MONTH') - DateTime)))  / (1 / (86400 / TM.timestep::float)))) * 100) END "coverage",
                CNT "cnt",
                SP.ID "sampling_point_id",
                12 "meantype",
                'summer year' as "meantype_string",
                'day' as "meantype_string"  
            FROM
            (
                SELECT 
                    DATE_TRUNC('year',TE.from_time) DATETIME,
                    AVG(TE.val) val,
                    COUNT(TE.val) cnt,
                    TE.sampling_point_id
                FROM
                        TIMEVALUES TE
                WHERE 1=1
                GROUP BY TE.sampling_point_id, DATE_TRUNC('year',TE.from_time)
                ORDER BY TE.sampling_point_id, DATE_TRUNC('year',TE.from_time)
            ) C,
            sampling_points SP, eea_times TM
            WHERE C.sampling_point_id = SP.id
            AND SP.time_resolution_id = TM.id
        """
        return sql

    @staticmethod
    def Period():
        sql = """
            WITH timevalues as 
            (
                SELECT 
                    o.from_time, o.to_time, o.sampling_point_id,
                    CASE 
                        WHEN o.observationverification_id <= %(verificationFlag)s AND (o.observationvalidity_id in (1,2,3,4) or %(useInvalidValues)s) AND (o.value != -9900) THEN  o.value
                        ELSE NULL 
                    END val
                FROM
                    observations o 
                WHERE 1=1 
                AND o.from_time >= %(fromTime)s
                AND o.from_time < %(toTime)s
                AND o.sampling_point_id IN %(ids)s
            ),
            timeseries as
            (
                select sp.id  "sampling_point_id", tm.timestep
                from sampling_points SP, eea_times TM
                WHERE SP.time_resolution_id = TM.id
            )
            SELECT
                to_char (DATETIME, 'YYYY-MM-DD HH24:MI:SS') as "datetime",
                CASE 
                    WHEN ROUND((cnt/cnt_total::float)*100) >= %(coverage)s THEN ROUND(val,%(fraction)s)::double PRECISION
                ELSE NULL END "value",
                ROUND(val,%(fraction)s)::double PRECISION "actual_value",
                ROUND((cnt/cnt_total::float)*100) "coverage", 
                TS.sampling_point_id "sampling_point_id",
                999 "meantype",
                'aot40 vegetation' as "meantype_string",
                'period' as "meantype_string" 
            FROM
            (
                SELECT 
                    MAX(TE.from_time) DATETIME,
                    AVG(TE.val) val,
                    COUNT(TE.val) cnt,
                    COUNT(*) cnt_total,
                    TE.sampling_point_id
                FROM TIMEVALUES TE        
                GROUP BY TE.sampling_point_id                
            ) C,
            timeseries TS
            WHERE C.sampling_point_id = TS.sampling_point_id
        """
        return sql
