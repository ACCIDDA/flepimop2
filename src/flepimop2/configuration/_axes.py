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
__all__ = []

import math
from collections.abc import Iterable, Mapping
from itertools import pairwise
from typing import Annotated, Literal, Self

from pydantic import BaseModel, Field, model_validator

from flepimop2.typing import IdentifierString


def _increasing_numbers(values: object, *, minimum: int) -> tuple[float, ...] | None:
    """
    Read finite numbers in strictly increasing order.

    Returns:
        The numbers, or `None` if `values` are not such numbers.
    """
    if not isinstance(values, Iterable) or isinstance(values, str | bytes | Mapping):
        return None
    try:
        numbers = tuple(float(value) for value in values)
    except (TypeError, ValueError, OverflowError):
        return None
    if (
        len(numbers) < minimum
        or not all(map(math.isfinite, numbers))
        or any(a >= b for a, b in pairwise(numbers))
    ):
        return None
    return numbers


class ContinuousAxisModel(BaseModel):
    """
    Configuration model for a continuous (float) axis.

    Attributes:
        kind: Discriminator field; always `"continuous"`.
        domain: A `[lo, hi]` pair of floats defining the axis extent. Required with
            `size`. Otherwise it defaults to the first and last of `edges` or `points`.
        size: Number of points. With `edges` or `points` it follows from
            them.
        spacing: Whether points are spaced `"linear"` or `"log"`-uniformly. It is
            `None` with `edges` or `points`.
        edges: Increasing bin edges, one more than there are bins. The points of the
            axis are the midpoints of the bins.
        points: Increasing points. The axis then has no bins.

    Notes:
        Give one of `size`, `edges` and `points`. A `domain` or `size` given with
        `edges` or `points` must agree with them: `edges` start and end at the domain,
        and `points` are within it.

    Examples:
        >>> from flepimop2.configuration._axes import ContinuousAxisModel
        >>> ContinuousAxisModel(domain=(0.0, 12.0), size=5, spacing="linear")
        ContinuousAxisModel(kind='continuous', domain=(0.0, 12.0), size=5, spacing='linear', edges=None, points=None)
        >>> ages = ContinuousAxisModel.model_validate({
        ...     "edges": [0, 1, 5, 18, 65, 100]
        ... })
        >>> ages.domain, ages.size
        ((0.0, 100.0), 5)

        In a configuration file:

        ```yaml
        axes:
          age:
            kind: continuous
            edges: [0, 1, 5, 18, 65, 100]
          dose:
            kind: continuous
            points: [0.0, 0.5, 2.0, 10.0]
        ```
    """  # noqa: E501

    kind: Literal["continuous"] = "continuous"
    domain: tuple[float, float]
    size: int = Field(gt=1)
    spacing: Literal["linear", "log"] | None = "linear"
    edges: tuple[float, ...] | None = None
    points: tuple[float, ...] | None = None

    @model_validator(mode="before")
    @classmethod
    def _derive_from_explicit_values(cls, data: object) -> object:
        """
        Fill in the domain, size and spacing of an axis with explicit values.

        Returns:
            The input, with the fields that follow from `edges` or `points`.

        Raises:
            ValueError: If both `edges` and `points` are given, if `spacing` is given
                with one of them, or if they are not increasing numbers.

        Examples:
            >>> from flepimop2.configuration._axes import ContinuousAxisModel
            >>> ContinuousAxisModel.model_validate({"points": [0.0, 0.5, 2.0]}).domain
            (0.0, 2.0)
            >>> ContinuousAxisModel.model_validate({"points": [0.0, 2.0, 0.5]})
            Traceback (most recent call last):
                ...
            pydantic_core._pydantic_core.ValidationError: 1 validation error for ContinuousAxisModel
              Value error, 'points' must be at least 2 finite numbers in increasing order, given [0.0, 2.0, 0.5] [...]
                For further information visit ...
        """  # noqa: E501
        if not isinstance(data, Mapping):
            return data
        given = [name for name in ("edges", "points") if data.get(name) is not None]
        if not given:
            return data
        if len(given) > 1:
            msg = "give either 'edges' or 'points', not both"
            raise ValueError(msg)
        name = given[0]
        if data.get("spacing") is not None:
            msg = f"'spacing' cannot be given with '{name}'"
            raise ValueError(msg)
        values = _increasing_numbers(data[name], minimum=3 if name == "edges" else 2)
        if values is None:
            msg = (
                f"'{name}' must be at least {3 if name == 'edges' else 2} finite "
                f"numbers in increasing order, given {data[name]!r}"
            )
            raise ValueError(msg)
        derived = {**data, name: values, "spacing": None}
        if derived.get("domain") is None:
            derived["domain"] = (values[0], values[-1])
        if derived.get("size") is None:
            derived["size"] = len(values) - (name == "edges")
        return derived

    @model_validator(mode="after")
    def _validate_domain_and_size(self) -> Self:
        """
        Validate the domain and size of the axis.

        Returns:
            The validated `ContinuousAxisModel` instance.

        Raises:
            ValueError: If the lower bound of the domain is not less than the upper
                bound.
            ValueError: If `spacing` is `"log"` and the lower bound of the domain is
                not strictly positive.
            ValueError: If `spacing` is `None` without `edges` or `points`.

        Examples:
            >>> from flepimop2.configuration._axes import ContinuousAxisModel
            >>> ContinuousAxisModel(domain=[0.0, 10.0], size=5)
            ContinuousAxisModel(kind='continuous', domain=(0.0, 10.0), size=5, spacing='linear', edges=None, points=None)
            >>> ContinuousAxisModel(domain=[10.0, 0.0], size=5)
            Traceback (most recent call last):
                ...
            pydantic_core._pydantic_core.ValidationError: 1 validation error for ContinuousAxisModel
              Value error, lower bound, 10.0, must be strictly less than upper bound, 0.0 [...]
                For further information visit ...
            >>> ContinuousAxisModel(domain=[0.0, 0.0], size=5)
            Traceback (most recent call last):
                ...
            pydantic_core._pydantic_core.ValidationError: 1 validation error for ContinuousAxisModel
              Value error, lower bound, 0.0, must be strictly less than upper bound, 0.0 [...]
                For further information visit ...
            >>> ContinuousAxisModel(domain=[-1.0, 1.0], size=5, spacing="log")
            Traceback (most recent call last):
                ...
            pydantic_core._pydantic_core.ValidationError: 1 validation error for ContinuousAxisModel
              Value error, log spacing requires a strictly positive lower bound, given -1.0 [...]
                For further information visit ...
        """  # noqa: E501
        lo, hi = self.domain
        if lo >= hi:
            msg = f"lower bound, {lo}, must be strictly less than upper bound, {hi}"
            raise ValueError(msg)
        if self.spacing == "log" and lo <= 0:
            msg = f"log spacing requires a strictly positive lower bound, given {lo}"
            raise ValueError(msg)
        if self.spacing is None and self.edges is None and self.points is None:
            msg = "'spacing' must be 'linear' or 'log' without 'edges' or 'points'"
            raise ValueError(msg)
        return self

    @model_validator(mode="after")
    def _validate_explicit_values(self) -> Self:
        """
        Validate that `edges` and `points` agree with `domain` and `size`.

        Returns:
            The validated `ContinuousAxisModel` instance.

        Raises:
            ValueError: If they do not agree.
        """
        name = "points" if self.edges is None else "edges"
        values = self.points if self.edges is None else self.edges
        if values is None:
            return self
        size = len(values) - (name == "edges")
        if self.size != size:
            msg = f"'size' is {self.size}, but '{name}' gives {size} positions"
            raise ValueError(msg)
        lo, hi = self.domain
        if name == "edges" and (lo, hi) != (values[0], values[-1]):
            msg = (
                f"'edges' must start and end at the domain, ({lo}, {hi}), "
                f"given {values[0]} and {values[-1]}"
            )
            raise ValueError(msg)
        if values[0] < lo or values[-1] > hi:
            msg = f"'points' must be within the domain, ({lo}, {hi}), given {values}"
            raise ValueError(msg)
        return self


class CategoricalAxisModel(BaseModel):
    """
    Configuration model for a categorical axis.

    Attributes:
        kind: Discriminator field; always `"categorical"`.
        labels: Ordered sequence of string category labels.
        values: Integer values associated with each label (e.g. for ordinal data
            or spline interpolation). Must be the same length as `labels`.
            Defaults to `1, 2, ..., N` where `N` is `len(labels)`.

    Examples:
        >>> from flepimop2.configuration._axes import CategoricalAxisModel
        >>> CategoricalAxisModel(labels=("foo", "bar", "baz"))
        CategoricalAxisModel(kind='categorical', labels=('foo', 'bar', 'baz'), values=(1, 2, 3))
    """  # noqa: E501

    kind: Literal["categorical"] = "categorical"
    labels: tuple[str, ...] = Field(min_length=1)
    values: tuple[int, ...] = Field(
        default_factory=lambda data: tuple(range(1, len(data["labels"]) + 1))
    )

    @model_validator(mode="after")
    def _validate_values_length(self) -> Self:
        """
        Validate that `values` have the same length as `labels`.

        Returns:
            The validated `CategoricalAxisModel` instance.

        Raises:
            ValueError: If `values` length does not match the length of `labels`.

        Examples:
            >>> from flepimop2.configuration._axes import CategoricalAxisModel
            >>> CategoricalAxisModel(labels=["a", "b"])
            CategoricalAxisModel(kind='categorical', labels=('a', 'b'), values=(1, 2))
            >>> CategoricalAxisModel(labels=["a", "b"], values=[1, 2])
            CategoricalAxisModel(kind='categorical', labels=('a', 'b'), values=(1, 2))
            >>> CategoricalAxisModel(labels=["a", "b"], values=[1])
            Traceback (most recent call last):
                ...
            pydantic_core._pydantic_core.ValidationError: 1 validation error for CategoricalAxisModel
              Value error, the length of 'values', 1, must match the length of 'labels', 2 [...]
                For further information visit ...
            >>> CategoricalAxisModel(labels=["a", "b"], values=[1, 2, 3])
            Traceback (most recent call last):
                ...
            pydantic_core._pydantic_core.ValidationError: 1 validation error for CategoricalAxisModel
              Value error, the length of 'values', 3, must match the length of 'labels', 2 [...]
                For further information visit ...

        """  # noqa: E501
        if (len_values := len(self.values)) != (len_labels := len(self.labels)):
            msg = (
                f"the length of 'values', {len_values}, must "
                f"match the length of 'labels', {len_labels}"
            )
            raise ValueError(msg)
        return self


AxisModel = Annotated[
    ContinuousAxisModel | CategoricalAxisModel,
    Field(discriminator="kind"),
]
"""Discriminated union of all axis configuration models."""

AxesGroupModel = dict[IdentifierString, AxisModel]
"""Type alias for the `axes` block in a configuration file."""
