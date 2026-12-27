"""Estimate THSW (temperature-humidity-sun-wind index) for WeeWX.

Uses the Steadman apparent temperature formula that includes radiation:

    AT = Ta + 0.348*e - 0.70*ws + 0.70*Q/(ws + 10) - 4.25

Q is the net radiation absorbed by the body. It is not measured, so it is
estimated here as solar_factor * solar radiation. This is not the Davis formula.

Also provides 'radiation' from 'illuminance', for records that hold only lux.
"""
import math

import weewx
import weewx.units
import weewx.xtypes
from weewx.engine import StdService
from weewx.units import ValueTuple

# Approximate lux per W/m^2 for sunlight
LUX_PER_WM2 = 126.7

REQUIRED = ('outTemp', 'outHumidity', 'windSpeed', 'radiation')


def thsw_C(t_C, rh, ws_mps, radiation, solar_factor=0.12):
    """Return THSW in degrees C. Wind is in m/s, radiation in W/m^2."""
    e = rh / 100.0 * 6.105 * math.exp(17.27 * t_C / (237.7 + t_C))
    q = solar_factor * max(radiation, 0.0)
    return t_C + 0.348 * e - 0.70 * ws_mps + 0.70 * q / (ws_mps + 10.0) - 4.25


class THSW(weewx.xtypes.XType):
    def __init__(self, solar_factor):
        self.solar_factor = solar_factor

    def get_scalar(self, obs_type, record, db_manager=None, **option_dict):
        if obs_type == 'radiation':
            if record is None or record.get('illuminance') is None:
                raise weewx.CannotCalculate(obs_type)
            return ValueTuple(record['illuminance'] / LUX_PER_WM2,
                              'watt_per_meter_squared', 'group_radiation')
        if obs_type != 'THSW':
            raise weewx.UnknownType(obs_type)
        if record is None or any(record.get(k) is None for k in REQUIRED):
            raise weewx.CannotCalculate(obs_type)
        data = weewx.units.to_METRICWX({k: record[k] for k in REQUIRED + ('usUnits',)})
        value = thsw_C(data['outTemp'], data['outHumidity'], data['windSpeed'],
                       data['radiation'], self.solar_factor)
        return ValueTuple(value, 'degree_C', 'group_temperature')


class THSWService(StdService):
    """Register the THSW and radiation types with WeeWX."""

    def __init__(self, engine, config_dict):
        super().__init__(engine, config_dict)
        factor = float(config_dict.get('THSW', {}).get('solar_factor', 0.12))
        self.xtype = THSW(factor)
        weewx.xtypes.xtypes.append(self.xtype)

    def shutDown(self):
        if self.xtype in weewx.xtypes.xtypes:
            weewx.xtypes.xtypes.remove(self.xtype)
