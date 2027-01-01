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
"""Abstract class for Dynamic Systems."""

__all__ = [
    "Flepimop2ValidationError",
    "SystemABC",
    "SystemProtocol",
    "ValidationIssue",
    "build",
]

import inspect
from abc import abstractmethod
from collections.abc import Callable
from typing import Any

from pydantic import PrivateAttr

from flepimop2._utils._checked_partial import _checked_partial, _consolidate_args
from flepimop2._utils._module import _build
from flepimop2.axis import AxisCollection
from flepimop2.exceptions import Flepimop2ValidationError, ValidationIssue
from flepimop2.module import ModuleBase
from flepimop2.parameter.abc import (
    ModelStateSpecification,
    ParameterRequest,
    ParameterValue,
)
from flepimop2.typing import (
    Array,
    IdentifierString,
    StateChangeEnum,
    SystemProtocol,
    override,
)


class SystemABC(ModuleBase, module_namespace="system"):
    """
    Abstract class for Dynamic Systems.

    Attributes:
        module: The fully-qualified module name for the system.
        state_change: The type of state change.
        options: Optional dictionary of additional options the system exposes for
            `flepimop2` to take advantage of.

    """

    state_change: StateChangeEnum

    def bind(
        self,
        params: dict[IdentifierString, Any] | None = None,
        **kwargs: Any,
    ) -> SystemProtocol:
        """
        Create a particular SystemProtocol.

        `bind()` translates a generic model specification into a particular
        realization. This can include statically defining parameters, but can
        also be called with no arguments to simply get the most flexible
        SystemProtocol available.

        Args:
            params: A dictionary of parameters to statically define for the system.
            **kwargs: Additional parameters to statically define for the system.

        Returns:
            A stepper function for this system with static parameters defined.

        Raises:
            TypeError: If params contains "time" or "state" keys,
                or parameters not in the System definition,
                or if the parameter values are incompatible with System definition.
        """  # noqa: DOC502
        checked_pars = _consolidate_args(
            forbidden={"time", "state"}, params=params, **kwargs
        )
        return self._bind_impl(params=checked_pars)

    @abstractmethod
    def _bind_impl(
        self, params: dict[IdentifierString, Any] | None = None
    ) -> SystemProtocol:
        """
        Abstract method to create a particular SystemProtocol.

        Concrete implementations of SystemABC must implement this method to
        define how to create a SystemProtocol with static parameters.

        Args:
            params: A dictionary of parameters to statically define for the System.

        Returns:
            A SystemProtocol for this System with static parameters defined.

        Raises:
            TypeError: If params contains "time" or "state" keys,
                or parameters not in the System definition,
                or if the parameter values are incompatible with System definition.
        """
        msg = "Concrete implementations must implement _bind_impl."
        raise NotImplementedError(msg)

    def step(self, time: float, state: Array, **params: ParameterValue) -> Array:
        """
        Perform a single step of the system's dynamics.

        Details:
            This method is only intended to be used for troubleshooting. Calling
            this method simply routes to `bind()` and then invokes the resulting
            SystemProtocol with the provided arguments.

        Args:
            time: The current time.
            state: The current state array.
            **params: Additional parameters for the stepper.

        Returns:
            The next state array after one step.
        """
        return self.bind()(time, state, **params)

    def requested_parameters(
        self,
        axes: AxisCollection,  # noqa: ARG002
    ) -> dict[IdentifierString, ParameterRequest]:
        """
        Infer parameter requests from the unbound stepper signature by default.

        Args:
            axes: Resolved runtime axes for the active simulation.

        Returns:
            A mapping of parameter names to runtime parameter requests.

        Notes:
            Parameters with default values are treated as optional scalar inputs.
            Subclasses are encouraged to override this method when they need
            broadcasting behavior or named-axis shapes that cannot be recovered
            from plain Python annotations.
        """
        requests: dict[IdentifierString, ParameterRequest] = {}
        signature = inspect.signature(self.bind())
        for name, parameter in signature.parameters.items():
            if name in {"time", "state"}:
                continue
            if parameter.kind in {
                inspect.Parameter.VAR_KEYWORD,
                inspect.Parameter.VAR_POSITIONAL,
            }:
                continue
            requests[name] = ParameterRequest(
                name=name,
                optional=parameter.default is not inspect.Parameter.empty,
            )
        return requests

    def set_axes(self, axes: AxisCollection) -> None:
        """
        Receive the axes of the simulation.

        Each simulator calls this once when it is constructed, before the engine
        validates the system. The default does nothing.

        Args:
            axes: Resolved runtime axes for the active simulation.

        Notes:
            Override this in systems that need the axes to complete their definition,
            for example to offer options that depend on the axes to the engine. Raise
            an error here if the system cannot use the axes. Two simulators can share
            a system, so a later call may pass other axes. `validate_module` can run
            before any axes are known.
        """

    def model_state(  # noqa: PLR6301
        self,
        axes: AxisCollection,  # noqa: ARG002
    ) -> ModelStateSpecification | None:
        """
        Return metadata describing how parameters assemble the model state.

        Args:
            axes: Resolved runtime axes for the active simulation.

        Returns:
            The runtime model-state specification, if defined.

        Notes:
            Override this in systems whose evolving state is assembled from configured
            parameter entries. For an age-by-region SEIR system, this could return
            `parameter_names=("S0", "E0", "I0", "R0")` with
            `axes=("region", "age")`, allowing an engine to stack those entries into
            an array shaped `(4, n_region, n_age)` or to keep them in dictionary form
            if that is more natural for the engine.
        """
        return None


class _AdapterSystem(SystemABC, module="flepimop2.system._adapter"):
    """A `SystemABC` which wraps a user-defined function."""

    state_change: StateChangeEnum

    _stepper: SystemProtocol = PrivateAttr()
    _requested_parameters_func: (
        Callable[[AxisCollection], dict[IdentifierString, ParameterRequest]] | None
    ) = PrivateAttr(default=None)
    _model_state_func: (
        Callable[[AxisCollection], ModelStateSpecification | None] | None
    ) = PrivateAttr(default=None)

    def __init__(
        self,
        state_change: StateChangeEnum,
        stepper: SystemProtocol,
        options: dict[IdentifierString, Any] | None = None,
        requested_parameters: (
            Callable[[AxisCollection], dict[IdentifierString, ParameterRequest]] | None
        ) = None,
        model_state: (
            Callable[[AxisCollection], ModelStateSpecification | None] | None
        ) = None,
    ) -> None:
        """
        Initialize the AdapterSystem with a state change and a stepper.

        Args:
            state_change: The type of state change for the system.
            stepper: A user-defined function that implements the system's dynamics.
            options: Optional dictionary of additional information about the system.
            requested_parameters: Optional callback declaring runtime parameter
                requests for the system.
            model_state: Optional callback declaring how parameters assemble the
                evolving model state.

        """
        super().__init__(
            state_change=state_change,
            options=options or {},
        )
        self._stepper = stepper
        self._requested_parameters_func = requested_parameters
        self._model_state_func = model_state

    @override
    def _bind_impl(
        self, params: dict[IdentifierString, Any] | None = None
    ) -> SystemProtocol:
        return _checked_partial(
            func=self._stepper,
            params=params,
        )

    @override
    def requested_parameters(
        self,
        axes: AxisCollection,
    ) -> dict[IdentifierString, ParameterRequest]:
        """Return adapter parameter requests from an explicit callback when provided."""
        if self._requested_parameters_func is not None:
            return self._requested_parameters_func(axes)
        return super().requested_parameters(axes)

    @override
    def model_state(self, axes: AxisCollection) -> ModelStateSpecification | None:
        """Return adapter model-state metadata from an explicit callback."""
        if self._model_state_func is not None:
            return self._model_state_func(axes)
        return super().model_state(axes)


def build(config: dict[IdentifierString, Any] | ModuleBase | str) -> SystemABC:
    """
    Build a `SystemABC` from a configuration dictionary.

    Args:
        config: Configuration dictionary or a `ModuleBase` instance. The
            configuration must define a `module`.

    Returns:
        The constructed system instance.

    """
    return _build(config, "system", SystemABC)  # type: ignore[type-abstract]


def wrap(
    stepper: SystemProtocol,
    state_change: StateChangeEnum,
    options: dict[IdentifierString, Any] | None = None,
    *,
    requested_parameters: (
        Callable[[AxisCollection], dict[IdentifierString, ParameterRequest]] | None
    ) = None,
    model_state: (
        Callable[[AxisCollection], ModelStateSpecification | None] | None
    ) = None,
) -> SystemABC:
    """
    Adapt a user-defined function into a `SystemABC`.

    Args:
        stepper: A user-defined function that implements the system's dynamics.
        state_change: The type of state change for the system.
        options: Optional dictionary of additional information about the system.
        requested_parameters: Optional callback declaring runtime parameter requests
            for the system.
        model_state: Optional callback declaring how parameters assemble the evolving
            model state.

    Returns:
        A `SystemABC` instance that wraps the provided stepper function.

    Raises:
        TypeError: If the provided stepper function does not conform to the expected
            signature or if offered an erroneous state_change.
    """
    if not isinstance(state_change, StateChangeEnum):
        msg = (
            "state_change must be an instance of StateChangeEnum; "
            f"got {type(state_change)}."
        )
        raise TypeError(msg)
    if state_change == StateChangeEnum.ERROR:
        msg = "state_change cannot be StateChangeEnum.ERROR for a valid system."
        raise TypeError(msg)

    return _AdapterSystem(
        state_change=state_change,
        stepper=stepper,
        options=options,
        requested_parameters=requested_parameters,
        model_state=model_state,
    )
