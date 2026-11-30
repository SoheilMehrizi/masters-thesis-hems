"""Observation-reconstructed recurrent thermal Twin, independent of the plant.

Current irradiation and occupancy are explicit simulator sensor assumptions.
Future values are not read. One-step control predictions use current sensors;
completed thermal demand is estimated from electrical meters and nominal COP.
"""
from hems_sim.controllers.rule_based import TEMPERATURE, OUTDOOR
from hems_sim.simulation.home_observations import completed_thermal_features, nominal_cop


class RecurrentThermalTwin:
    def __init__(self, reference, start_step):
        self.reference = reference
        self.start_step = start_step
        self.next_step = start_step
        self._history = []
        self._hidden = None

    def _window(self, current):
        names, count = self.reference.feature_names, self.reference.lookback
        if len(self._history) < count:
            return None
        # At interval t, indoor samples are t-lookback .. t-1; all other
        # features are t-lookback+1 .. t. Match vendor lag semantics exactly.
        indoor = self._history[-count:]
        exogenous = [*self._history[-count + 1:], current]
        return [[past[TEMPERATURE] if name == TEMPERATURE else present[name]
                 for name in names] for past, present in zip(indoor, exogenous, strict=True)]

    def predict(self, opening, heating_kw, cooling_kw, *, heating_scale=1., cooling_scale=1., offset_c=0.):
        if opening.step != self.next_step:
            raise ValueError('Thermal Twin cutoff mismatch')
        if min(heating_kw, cooling_kw) < 0 or min(heating_kw, cooling_kw) > 0:
            raise ValueError('Invalid heat/cool combination')
        features = dict(opening.thermal_features)
        nominal = self.reference.nominal_parameters()
        for mode, power, scale in (('heating', heating_kw, heating_scale), ('cooling', cooling_kw, cooling_scale)):
            features[mode + '_demand'] = power * scale * nominal_cop(
                nominal['hvac_' + mode], features[OUTDOOR], heating=mode == 'heating')
        window = self._window(features)
        if window is None:
            return None
        temperature, _ = self.reference.recurrent_window(window, self._hidden)
        return temperature + offset_c

    def assimilate(self, opening, settled):
        if opening.step != self.next_step:
            raise ValueError('Out-of-order thermal evidence')
        row = completed_thermal_features(opening, settled, self.reference.nominal_parameters())
        window = self._window(row)
        prediction = None
        if window is not None:
            prediction, self._hidden = self.reference.recurrent_window(window, self._hidden)
        self._history.append(row)
        self._history = self._history[-self.reference.lookback:]
        self.next_step += 1
        return prediction
