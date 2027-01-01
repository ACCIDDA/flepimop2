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
"""Unit tests for the `ContinuousAxisModel` class."""

from collections.abc import Callable
from typing import Literal

import numpy as np
import pytest
from pydantic import ValidationError

from flepimop2.configuration._axes import ContinuousAxisModel


@pytest.mark.parametrize(
    ("domain", "size", "spacing"),
    [
        ((0.0, 1.0), 2, "linear"),
        ((1.0, 100.0), 5, "log"),
        ((0.0, 12.0), 20, "linear"),
    ],
)
def test_continuous_axis_model_valid(
    domain: tuple[float, float], size: int, spacing: Literal["linear", "log"]
) -> None:
    """Test that valid continuous axis configurations are accepted."""
    m = ContinuousAxisModel(domain=domain, size=size, spacing=spacing)
    assert m.kind == "continuous"
    assert m.domain == domain
    assert m.size == size
    assert m.spacing == spacing


def test_continuous_axis_model_default_spacing() -> None:
    """Test that spacing defaults to 'linear'."""
    m = ContinuousAxisModel(domain=(0.0, 1.0), size=2)
    assert m.spacing == "linear"


@pytest.mark.parametrize(
    ("domain", "size", "spacing"),
    [
        ((5.0, 0.0), 3, "linear"),  # reversed domain
        ((1.0, 1.0), 3, "linear"),  # equal bounds
        ((0.0, 1.0), 1, "linear"),  # size not > 1
        ((0.0, 10.0), 3, "log"),  # log with non-positive lower bound
        ((-1.0, 10.0), 3, "log"),  # log with negative lower bound
    ],
)
def test_continuous_axis_model_invalid(
    domain: tuple[float, float], size: int, spacing: Literal["linear", "log"]
) -> None:
    """Test that invalid continuous axis configurations raise ValidationError."""
    with pytest.raises(ValidationError):
        ContinuousAxisModel(domain=domain, size=size, spacing=spacing)


def test_explicit_edges_define_the_other_fields() -> None:
    """The domain and size follow from the edges, and survive a round trip."""
    m = ContinuousAxisModel.model_validate({"edges": [0, 1, 5, 18, 65, 100]})
    assert m.domain == (0.0, 100.0)
    assert m.size == 5
    assert m.spacing is None
    assert ContinuousAxisModel.model_validate(m.model_dump()) == m


def test_explicit_points_define_the_other_fields() -> None:
    """Points may lie inside a wider domain."""
    m = ContinuousAxisModel.model_validate({"points": [0.0, 0.5, 2.0]})
    assert m.domain == (0.0, 2.0)
    m = ContinuousAxisModel.model_validate({"points": [0.5, 2.0], "domain": [0, 10]})
    assert m.domain == (0.0, 10.0)
    assert m.size == 2
    assert ContinuousAxisModel.model_validate(m.model_dump()) == m


@pytest.mark.parametrize(
    ("config", "message"),
    [
        ({"edges": [0, 1, 2], "points": [0, 1]}, "either 'edges' or 'points'"),
        ({"edges": [0, 1, 2], "spacing": "log"}, "'spacing' cannot be given"),
        ({"edges": [0, 1, 2], "size": 3}, "'size' is 3, but 'edges' gives 2"),
        ({"points": [0, 1, 2], "size": 2}, "'size' is 2, but 'points' gives 3"),
        ({"edges": [0, 1, 2], "domain": [0, 3]}, "start and end at the domain"),
        ({"points": [0, 1, 2], "domain": [0, 1.5]}, "within the domain"),
        ({"domain": [0, 1], "size": 2, "spacing": None}, "'spacing' must be"),
        ({"domain": [0, 1]}, "Field required"),
        ({"size": 2}, "Field required"),
    ],
)
def test_explicit_values_invalid(config: dict[str, object], message: str) -> None:
    """Conflicting or unordered values are refused."""
    with pytest.raises(ValidationError, match=message):
        ContinuousAxisModel.model_validate(config)


@pytest.mark.parametrize(
    "values",
    [
        [0, 2, 1, 3],
        [0, 1, 1, 3],
        [10, 5, 0],
        [0, float("nan"), 3],
        [0, 1, float("inf")],
        [0],
        [],
        ["a", "b", "c"],
        [[0, 1], [1, 2], [2, 3]],
        "012",
        5,
        {0: 1, 1: 2, 2: 3},
    ],
)
@pytest.mark.parametrize("name", ["edges", "points"])
def test_explicit_values_not_increasing_numbers(name: str, values: object) -> None:
    """One message names the field, without errors for derived fields."""
    with pytest.raises(ValidationError, match=f"'{name}' must be at least") as error:
        ContinuousAxisModel.model_validate({name: values})
    assert error.value.error_count() == 1


@pytest.mark.parametrize("convert", [np.asarray, iter, tuple])
def test_explicit_values_from_python(convert: Callable[[list[float]], object]) -> None:
    """Arrays and iterators are read like lists."""
    values = [0.0, 1.0, 5.0]
    m = ContinuousAxisModel.model_validate({"edges": convert(values)})
    assert m == ContinuousAxisModel.model_validate({"edges": values})
