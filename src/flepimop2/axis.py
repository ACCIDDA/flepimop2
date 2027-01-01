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
"""Runtime axis types and helpers."""

__all__ = ["Axis", "AxisCollection", "ResolvedAxisConfig", "ResolvedShape"]

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise
from typing import Literal, TypeVar, overload

import numpy as np
from pydantic import TypeAdapter

from flepimop2.configuration._axes import (
    AxesGroupModel,
    CategoricalAxisModel,
    ContinuousAxisModel,
)
from flepimop2.typing import IdentifierString

ResolvedAxisConfig = (
    AxesGroupModel | Mapping[IdentifierString, object] | dict[IdentifierString, object]
)
T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class ResolvedShape:
    """A named runtime shape resolved against a concrete axis collection."""

    axis_names: tuple[IdentifierString, ...] = ()
    sizes: tuple[int, ...] = ()

    def __post_init__(self) -> None:
        """
        Validate the number of axis names and sizes match.

        Raises:
            ValueError: If `axis_names` and `sizes` do not have matching lengths.

        Examples:
            >>> from flepimop2.axis import ResolvedShape
            >>> ResolvedShape(axis_names=("age", "time"), sizes=(3, 4))
            ResolvedShape(axis_names=('age', 'time'), sizes=(3, 4))
            >>> ResolvedShape(axis_names=("age",), sizes=(3, 4))
            Traceback (most recent call last):
                ...
            ValueError: ResolvedShape axis_names and sizes must have matching lengths; got 1 names and 2 sizes.
        """  # noqa: E501
        if len(self.axis_names) != len(self.sizes):
            msg = (
                "ResolvedShape axis_names and sizes must have matching lengths; "
                f"got {len(self.axis_names)} names and {len(self.sizes)} sizes."
            )
            raise ValueError(msg)


@dataclass(frozen=True, slots=True)
class Axis:
    """
    Resolved Runtime Axis.

    Describe one named axis after configuration has been validated and converted
    into runtime metadata.

    Attributes:
        name: Stable axis name used by systems and parameters.
        kind: Whether the axis is continuous or categorical.
        size: Number of positions along the axis.
        labels: Optional labels for categorical axes.
        values: Optional integer values associated with categorical labels.
        domain: Closed numeric domain for continuous axes.
        spacing: Spacing rule for continuous axes without explicit values.
        edges: Explicit bin edges of a continuous axis.
        coordinates: Explicit points of a continuous axis without bins.

    Notes:
        Continuous axes intentionally support both point-style and bin-style
        calculations. The same axis can expose representative points via
        `points()` and intervals via `bins()`, so systems and parameters can use
        whichever view is appropriate without introducing incompatible axis
        definitions.
    """

    name: IdentifierString
    kind: Literal["continuous", "categorical"]
    size: int
    labels: tuple[str, ...] | None = None
    values: tuple[int, ...] | None = None
    domain: tuple[float, float] | None = None
    spacing: Literal["linear", "log"] | None = None
    edges: tuple[float, ...] | None = None
    coordinates: tuple[float, ...] | None = None

    def _continuous_domain(self) -> tuple[float, float]:
        """
        Validate Continuous Axis Metadata.

        Ensure this axis can support continuous point and bin helpers.

        Returns:
            The continuous axis domain as `(lower, upper)`.

        Raises:
            TypeError: If this is not a continuous axis.
            ValueError: If the continuous axis is missing its domain, or has
                neither a spacing nor explicit values.

        Examples:
            >>> from flepimop2.axis import Axis
            >>> axis = Axis(
            ...     name="time",
            ...     kind="continuous",
            ...     size=4,
            ...     domain=(0.0, 8.0),
            ...     spacing="linear",
            ... )
            >>> axis._continuous_domain()
            (0.0, 8.0)
            >>> Axis(name="age", kind="categorical", size=2)._continuous_domain()
            Traceback (most recent call last):
                ...
            TypeError: Axis 'age' is 'categorical'; only continuous axes support point and bin helpers.
            >>> Axis(
            ...     name="time",
            ...     kind="continuous",
            ...     size=4,
            ... )._continuous_domain()
            Traceback (most recent call last):
                ...
            ValueError: Continuous axis 'time' must define its domain and its spacing, edges or coordinates to derive point or bin helpers.
        """  # noqa: E501
        if self.kind != "continuous":
            msg = (
                f"Axis '{self.name}' is {self.kind!r}; only continuous axes "
                "support point and bin helpers."
            )
            raise TypeError(msg)
        explicit = self.edges is not None or self.coordinates is not None
        if self.domain is None or (self.spacing is None and not explicit):
            msg = (
                f"Continuous axis '{self.name}' must define its domain and its "
                "spacing, edges or coordinates to derive point or bin helpers."
            )
            raise ValueError(msg)
        return self.domain

    def bin_edges(self) -> tuple[float, ...]:
        """
        Continuous Bin Edges.

        Partition a continuous axis domain into `size` bins.

        Returns:
            The bin-edge coordinates with length `size + 1`.

        Raises:
            ValueError: If the axis has explicit points, which do not define bins.

        Notes:
            Explicit edges are returned unchanged. Linear axes use
            `np.linspace(lower, upper, size + 1)`. Log axes use
            `np.geomspace(lower, upper, size + 1)`.

        Examples:
            >>> from flepimop2.axis import Axis
            >>> axis = Axis(
            ...     name="time",
            ...     kind="continuous",
            ...     size=4,
            ...     domain=(0.0, 8.0),
            ...     spacing="linear",
            ... )
            >>> axis.bin_edges()
            (0.0, 2.0, 4.0, 6.0, 8.0)
        """
        lo, hi = self._continuous_domain()
        if self.edges is not None:
            return self.edges
        if self.coordinates is not None:
            msg = (
                f"Continuous axis '{self.name}' is defined by points and has no bins. "
                "Define it by its edges to use bins."
            )
            raise ValueError(msg)
        if self.spacing == "linear":
            edges = np.linspace(lo, hi, self.size + 1, dtype=np.float64)
        else:
            edges = np.geomspace(lo, hi, self.size + 1, dtype=np.float64)
        return tuple(edges.tolist())

    def bins(self) -> tuple[tuple[float, float], ...]:
        """
        Continuous Bin Intervals.

        Return half-open-style interval metadata for each continuous bin.

        Returns:
            A tuple of `(lower, upper)` bin intervals with length `size`.

        Examples:
            >>> from flepimop2.axis import Axis
            >>> axis = Axis(
            ...     name="time",
            ...     kind="continuous",
            ...     size=2,
            ...     domain=(0.0, 4.0),
            ...     spacing="linear",
            ... )
            >>> axis.bins()
            ((0.0, 2.0), (2.0, 4.0))
        """
        self._continuous_domain()
        edges = self.bin_edges()
        return tuple(pairwise(edges))

    def points(self) -> tuple[float, ...]:
        """
        Representative Continuous Points.

        Return the explicit points of the axis, or one representative point for each
        continuous bin.

        Returns:
            A tuple of representative point coordinates with length `size`.

        Notes:
            Points are the centroids of the bins returned by
            [Axis.bins][flepimop2.axis.Axis.bins], arithmetic midpoints for linear
            spacing and explicit edges, and geometric means for log spacing.

        Examples:
            >>> from pprint import pp
            >>> from flepimop2.axis import Axis
            >>> Axis(
            ...     name="time",
            ...     kind="continuous",
            ...     size=4,
            ...     domain=(0.0, 8.0),
            ...     spacing="linear",
            ... ).points()
            (1.0, 3.0, 5.0, 7.0)
            >>> pp(
            ...     Axis(
            ...         name="time",
            ...         kind="continuous",
            ...         size=4,
            ...         domain=(1e-9, 1e-3),
            ...         spacing="log",
            ...     ).points()
            ... )
            (5.623413251903491e-09,
             1.7782794100389227e-07,
             5.623413251903491e-06,
             0.0001778279410038923)
        """
        lo, hi = self._continuous_domain()
        if self.coordinates is not None:
            return self.coordinates
        if self.edges is not None:
            return tuple(0.5 * a + 0.5 * b for a, b in pairwise(self.edges))
        if self.spacing == "linear":
            edges = np.linspace(lo, hi, self.size + 1, dtype=np.float64)
            points = 0.5 * (edges[:-1] + edges[1:])
        else:
            edges = np.geomspace(lo, hi, self.size + 1, dtype=np.float64)
            points = np.sqrt(edges[:-1] * edges[1:])
        return tuple(points.tolist())

    @classmethod
    def from_model(
        cls,
        name: IdentifierString,
        model: ContinuousAxisModel | CategoricalAxisModel,
    ) -> "Axis":
        """
        Build an `Axis` from a configuration model.

        Returns:
            The resolved runtime axis.
        """
        if isinstance(model, ContinuousAxisModel):
            return cls(
                name=name,
                kind=model.kind,
                size=model.size,
                domain=model.domain,
                spacing=model.spacing,
                edges=model.edges,
                coordinates=model.points,
            )
        return cls(
            name=name,
            kind=model.kind,
            size=len(model.labels),
            labels=model.labels,
            values=model.values,
        )

    def select(self, labels: Sequence[str]) -> "Axis":
        """
        Return a new categorical Axis subsetted to the given labels.

        Args:
            labels: Ordered coordinate labels to retain.

        Returns:
            A new Axis with the selected labels.

        Raises:
            ValueError: If the axis is not categorical, or if any requested
                label is not present on this axis.

        Examples:
            >>> from flepimop2.axis import Axis
            >>> axis = Axis(
            ...     name="age",
            ...     kind="categorical",
            ...     size=3,
            ...     labels=("child", "adult", "senior"),
            ... )
            >>> sub = axis.select(["adult", "senior"])
            >>> sub.labels
            ('adult', 'senior')
            >>> sub.size
            2
        """
        if self.kind != "categorical" or self.labels is None:
            msg = f"Cannot select labels on non-categorical axis {self.name!r}."
            raise ValueError(msg)
        req_labels = tuple(labels)
        existing = set(self.labels)
        missing = [lbl for lbl in req_labels if lbl not in existing]
        if missing:
            msg = f"Unknown labels for axis {self.name!r}: {missing}."
            raise ValueError(msg)
        values = None
        if self.values is not None:
            label_to_val = dict(zip(self.labels, self.values, strict=False))
            values = tuple(label_to_val[lbl] for lbl in req_labels)
        return Axis(
            name=self.name,
            kind="categorical",
            size=len(req_labels),
            labels=req_labels,
            values=values,
        )


class AxisCollection(Mapping[IdentifierString, Axis]):
    """
    Runtime Axis Collection.

    Store resolved axes and provide lookup and named-shape helpers for systems,
    parameters, and engines.

    Notes:
        `AxisCollection` is the runtime entry point for working with named axes.
        Systems typically use it to resolve requested parameter shapes, while
        parameter modules use it to interpret declared axis names and inspect
        axis metadata such as labels or bin edges.

    Examples:
        >>> from flepimop2.axis import AxisCollection
        >>> axes = AxisCollection.from_config({
        ...     "age": {
        ...         "kind": "categorical",
        ...         "labels": ["age0_17", "age18_64", "age65_plus"],
        ...     },
        ...     "time": {
        ...         "kind": "continuous",
        ...         "domain": (0.0, 12.0),
        ...         "size": 4,
        ...     },
        ... })
        >>> axes.size("age")
        3
        >>> axes["age"].labels
        ('age0_17', 'age18_64', 'age65_plus')
        >>> axes["time"].bin_edges()
        (0.0, 3.0, 6.0, 9.0, 12.0)
        >>> axes.resolve_shape(("age", "time")).sizes
        (3, 4)
        >>> axes.resolve_shape(("region",))
        Traceback (most recent call last):
            ...
        KeyError: "Unknown axis names requested: ('region',)."
    """

    def __init__(self, axes: Mapping[IdentifierString, Axis] | None = None) -> None:
        """Initialize the collection with an optional axis mapping."""
        self._axes = dict(axes or {})

    @classmethod
    def from_config(cls, config: ResolvedAxisConfig) -> "AxisCollection":
        """
        Construct a runtime axis collection from configuration data.

        Returns:
            The resolved runtime axis collection.
        """
        validated = TypeAdapter(AxesGroupModel).validate_python(config)
        return cls({
            name: Axis.from_model(name, axis) for name, axis in validated.items()
        })

    def __getitem__(self, key: IdentifierString) -> Axis:
        """Return the axis for a given name."""
        return self._axes[key]

    def __iter__(self) -> Iterator[IdentifierString]:
        """
        Iterate over axis names in the collection.

        Returns:
            An iterator over axis names.
        """
        return iter(self._axes)

    def __len__(self) -> int:
        """Return the number of axes in the collection."""
        return len(self._axes)

    @overload
    def get(self, name: IdentifierString, /) -> Axis | None: ...

    @overload
    def get(self, name: IdentifierString, /, default: Axis) -> Axis: ...

    @overload
    def get(self, name: IdentifierString, /, default: T) -> Axis | T: ...

    def get(
        self, name: IdentifierString, /, default: T | None = None
    ) -> Axis | T | None:
        """
        Return a named axis, optionally providing a default.

        Returns:
            The resolved axis, or the provided default when missing.
        """
        return self._axes.get(name, default)

    def size(self, name: IdentifierString) -> int:
        """Return the size for a named axis."""
        return self[name].size

    def sizes(self, *names: IdentifierString) -> tuple[int, ...]:
        """Return the sizes for a sequence of named axes."""
        return tuple(self.size(name) for name in names)

    def resolve_shape(self, axis_names: Sequence[IdentifierString]) -> ResolvedShape:
        """
        Resolve a tuple of axis names into concrete dimension sizes.

        Returns:
            The resolved named shape.
        """
        names = tuple(axis_names)
        self._validate_axis_names(names)
        return ResolvedShape(axis_names=names, sizes=self.sizes(*names))

    def _validate_axis_names(self, axis_names: Sequence[IdentifierString]) -> None:
        """
        Validate that each named axis exists in the collection.

        Raises:
            KeyError: If any requested axis name does not exist.
        """
        missing = tuple(name for name in axis_names if name not in self._axes)
        if missing:
            msg = f"Unknown axis names requested: {missing}."
            raise KeyError(msg)

    def select(self, **subsets: Sequence[str] | str) -> "AxisCollection":
        """
        Return a new AxisCollection subsetting the specified axes to coordinate labels.

        Args:
            **subsets: Mapping of axis names to coordinate label sequences
                or a single label.

        Returns:
            A new AxisCollection containing the subsetted axes.

        Raises:
            KeyError: If an axis name is not present in this collection.

        Examples:
            >>> from flepimop2.axis import AxisCollection
            >>> axes = AxisCollection.from_config({
            ...     "age": {
            ...         "kind": "categorical",
            ...         "labels": ["child", "adult", "senior"],
            ...     },
            ...     "region": {"kind": "categorical", "labels": ["north", "south"]},
            ... })
            >>> sub = axes.select(age=["adult", "senior"])
            >>> sub["age"].labels
            ('adult', 'senior')
        """
        new_axes: dict[IdentifierString, Axis] = dict(self._axes)
        for name, val in subsets.items():
            axis_name = IdentifierString(name)
            if axis_name not in self._axes:
                msg = f"Unknown axis {name!r}."
                raise KeyError(msg)
            labels = (val,) if isinstance(val, str) else tuple(val)
            new_axes[axis_name] = self._axes[axis_name].select(labels)
        return AxisCollection(new_axes)

    @classmethod
    def filter(cls, **subsets: Sequence[str] | str) -> "AxisCollection":
        """
        Construct an AxisCollection from keyword coordinate filters.

        Convenience factory for creating categorical coordinate filters to pass
        to `BackendABC.read()`.

        Args:
            **subsets: Mapping of axis names to coordinate label sequences
                or a single label.

        Returns:
            An AxisCollection with categorical axes matching coordinate filters.

        Examples:
            >>> from flepimop2.axis import AxisCollection
            >>> axes = AxisCollection.filter(age=["young"], region="US")
            >>> axes["age"].labels
            ('young',)
            >>> axes["region"].labels
            ('US',)
        """
        axes: dict[IdentifierString, Axis] = {}
        for name, val in subsets.items():
            labels = (val,) if isinstance(val, str) else tuple(val)
            axis_name = IdentifierString(name)
            axes[axis_name] = Axis(
                name=axis_name,
                kind="categorical",
                size=len(labels),
                labels=labels,
            )
        return cls(axes)
