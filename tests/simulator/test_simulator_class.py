# flepimop2: The FLExible Pipeline for Interchangeable MOdel Processing
# Copyright (C) 2026  Carl Pearson, Joshua Macdonald, Timothy Willard
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.
"""Tests for simulator input resolution from system contracts."""

from pathlib import Path

import numpy as np
import pytest

from flepimop2.axis import AxisCollection
from flepimop2.configuration import ConfigurationModel
from flepimop2.engine.wrapper import WrapperEngine
from flepimop2.simulator import Simulator
from flepimop2.system.abc import SystemABC
from flepimop2.system.wrapper import WrapperSystem

ENGINE_SCRIPT = (
    Path(__file__).parent.parent
    / "engine"
    / "engine_wrapper_assets"
    / "dummy_engine.py"
)
SYSTEM_SCRIPT = (
    Path(__file__).parent.parent
    / "system"
    / "system_wrapper_assets"
    / "wrapper_system_with_extras.py"
)


def _configuration(output_root: Path) -> ConfigurationModel:
    """
    Describe a simulation with an age axis and wrapped scripts.

    Returns:
        The validated configuration.
    """
    return ConfigurationModel.model_validate({
        "axes": {
            "age": {
                "kind": "categorical",
                "labels": ["0-17", "18-64", "65+"],
            }
        },
        "systems": {
            "demo": {
                "module": "wrapper",
                "script": SYSTEM_SCRIPT,
                "state_change": "flow",
                "requested_parameters": {
                    "beta": None,
                    "gamma": {
                        "axes": ["age"],
                        "broadcast": True,
                    },
                },
                "model_state": {
                    "parameter_names": ["s0", "i0", "r0"],
                    "axes": ["age"],
                    "broadcast": True,
                    "labels": ["S", "I", "R"],
                },
            }
        },
        "engines": {
            "demo": {
                "module": "wrapper",
                "script": ENGINE_SCRIPT,
                "state_change": "flow",
            }
        },
        "backends": {"demo": {"module": "csv", "root": output_root}},
        "parameters": {
            "s0": {"module": "fixed", "value": 100.0},
            "i0": {"module": "fixed", "value": 1.0},
            "r0": {"module": "fixed", "value": 0.0},
            "beta": {"module": "fixed", "value": 0.3},
            "gamma": {"module": "fixed", "value": 0.1},
        },
        "simulate": {
            "demo": {
                "system": "demo",
                "engine": "demo",
                "backend": "demo",
                "times": [0.0, 1.0],
            }
        },
    })


def test_simulator_resolves_inputs_and_runs(
    tmp_path: Path,
) -> None:
    """Simulator should resolve structured inputs and execute the engine."""
    output_root = tmp_path / "model_output"
    output_root.mkdir()

    simulator = Simulator.from_configuration_model(_configuration(output_root))
    initial_state, params = simulator.resolve_inputs()

    assert simulator.target == "demo"
    assert tuple(initial_state) == ("s0", "i0", "r0")
    np.testing.assert_array_equal(initial_state["s0"].value, np.array([100.0] * 3))
    np.testing.assert_array_equal(initial_state["i0"].value, np.array([1.0] * 3))
    np.testing.assert_array_equal(initial_state["r0"].value, np.array([0.0] * 3))
    assert params["beta"].item() == pytest.approx(0.3)
    np.testing.assert_array_equal(params["gamma"].value, np.array([0.1, 0.1, 0.1]))

    result = simulator.run(initial_state, params)

    assert result.shape == (2, 10)
    result_array = np.asarray(result)
    np.testing.assert_array_equal(result_array[:, 0], np.array([0.0, 1.0]))
    np.testing.assert_array_equal(
        result_array[0, 1:],
        np.array([100.0, 100.0, 100.0, 1.0, 1.0, 1.0, 0.0, 0.0, 0.0]),
    )
    np.testing.assert_allclose(
        result_array[1, 1:],
        np.array([100.4, 100.4, 100.4, 1.4, 1.4, 1.4, 0.4, 0.4, 0.4]),
    )


def test_system_receives_the_axes_before_the_engine_validates_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An engine should validate a system that already knows its axes."""
    calls: list[str | AxisCollection] = []

    def set_axes(_system: WrapperSystem, axes: AxisCollection) -> None:
        calls.append(axes)

    def validate_system(_engine: WrapperEngine, _system: SystemABC) -> None:
        calls.append("validated")

    monkeypatch.setattr(WrapperSystem, "set_axes", set_axes)
    monkeypatch.setattr(WrapperEngine, "validate_system", validate_system)

    simulator = Simulator.from_configuration_model(_configuration(tmp_path))

    assert calls == [simulator.axes, "validated"]
    assert simulator.axes["age"].labels == ("0-17", "18-64", "65+")
