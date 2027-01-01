<!-- skip: start -->
# Implementing Custom Engines and Systems

This guide shows how to implement `EngineABC` and `SystemABC` modules so they can be used in `flepimop2` for simulation. This guide mirrors the external provider guide, but focuses only on the engine/system interfaces.

Below is a minimal example creating new `EulerEngine` and `SirSystem`. You can copy these into your own module(s) under the `flepimop2.engine` and `flepimop2.system` namespaces.

## What are systems and engines?

To answer this question, let's start from a more general picture of doing modeling. There's are lots elements to that task, but they generally build upon the foundation of "having a model". We think about creating that foundation in three steps: defining __model worlds__, translating those worlds into __model representations__, and using those representations to create __model implementations__.

A __model world__ defines the interesting processes and states, and generally what is "in" the model (endogenous dynamics) versus "out" (exogenous effects). For the classic SIR model, the model world is roughly "There are Susceptible, Infectious, and Recovered populations. Those populations interact at a constant rate, and when S and I interact some constant fraction of interactions convert S to I. The I population converts at a constant rate into R population." Note that this world definition only concerns the states (S, I, R) and processes (infection of S into I; recovery of I into R), not any formal mathematics.

A __model representation__ translates the world into a particular mathematical framework. Taking again the classic SIR model, ordinary differential equations for the states would be a representation. As would Gillespie-style stochastic equations, update rules for individuals on a network, and so on.

A __model implementation__ creates a computationally-useful version of those representations.

The `flepimop2` tool captures these three steps using the configuration files, **System**s, and **Engine**s. This enables users to focus as much as possible in the __model world__ step, while developers automate as much as possible with modules for the other steps. Put another way: people should think of what they write in `flepimop2` configuration files as expressing their __model worlds__. Then, a **System** module translates that expression into __model representations__. Finally, an **Engine** module converts **System**s into fully-usable calculators. With reliable calculators in hand, researchers can then rapidly conduct their scientific or public health analyses.

To make all that work, `flepimop2` provides standard object definitions so that these parts can work together.

## Example System Implementation (`SirSystem`)

While any given **System** object represents a particular model world, a **System** *module* should be a way to build *many* model worlds. Thus, a module that only builds SIR is really only building one world: while that can be run with different parameters and different initial conditions and so on, there's really only one structure.

For now, however, we'll stick with a module that only contains this single world. Since there's only the single world, we can implement all the pieces directly:

```python
--8<-- "assets/custom-engines-and-systems/sir.py"
```

Key elements in the system implementation:

- **SirSystem** inherits from **SystemABC**, which provides the Pydantic `BaseModel` foundation and all generic system capabilities automatically.
- `state_change` is a required field on every `SystemABC` subclass. Here it is given a fixed default since this system always uses the `FLOW` convention.
- `_stepper` is stored as a Pydantic `PrivateAttr` and wired up in `model_post_init`. Callables must be accessed and set through `self.__pydantic_private__["_stepper"]` rather than `self._stepper` to avoid Python's descriptor binding.
- The `module="sir"` class argument indicates how configuration files will indicate to use this module, i.e. `module: sir`.

## Engine Implementation (`EulerEngine`)

```python
--8<-- "assets/custom-engines-and-systems/euler.py"
```

Key elements in the engine implementation:

- `runner` drives the simulation by applying the stepper across time points. State, the `times` evaluation grid, and result boundaries all use the backend-neutral `Array` protocol.
- `EulerEngine` inherits `EngineABC` and stores its runner in `model_post_init` via `self.__pydantic_private__["_runner"]`. This pattern avoids descriptor binding that occurs when storing callables in `PrivateAttr` and accessing them via `self._runner`.
- `backend` advertises the array namespace required by the engine. Before invoking the runner, `Simulator` converts each `ParameterValue.value` once at the producer-to-engine boundary. Namespace discovery uses `array-api-compat`, so standard-compliant arrays and native arrays such as `torch.Tensor` follow the same path. Values already in that namespace retain their identity. Engines that operate on any Array-API namespace can keep the inherited `ArrayBackend.ANY` default and receive values unchanged.
- Backend advertisement and Array-API compatibility describe conversion semantics only. They do not promise that an engine supports JIT compilation, automatic differentiation, devices, sparse layouts, or every dtype for that backend; providers must document and test those capabilities separately.
- The `module="euler"` class argument indicates how configuration files will indicate to use this module, i.e. `module: euler`.
- `EulerEngine` implements the optional `validate_system` hook to ensure that the system is compatible.
- No `build(...)` function is needed - `flepimop2` calls `EulerEngine.model_validate(config)` directly.

## Array Backends and Extensibility

`flepimop2` supports interchangeable array backends so engines and parameters can utilize hardware acceleration (such as JAX or PyTorch) while maintaining interoperability across disparate modules.

### Builtin Backends

The standard backends are defined by [`ArrayBackend`](file:///home/holism/workspaces/ACCIDDA/flepimop2/src/flepimop2/typing.py):

- `ArrayBackend.NUMPY`: Standard NumPy ndarrays (`np.ndarray`).
- `ArrayBackend.JAX`: JAX DeviceArrays and tracer arrays (`jax.Array`).
- `ArrayBackend.TORCH`: PyTorch Tensors (`torch.Tensor`).
- `ArrayBackend.ANY`: Accepts any Array-API compliant structure without conversion.

### Backend Advertisement

Subclasses of `EngineABC` and `ParameterABC` declare their array requirement or output using `backend`:

```python
class MyJaxEngine(EngineABC, module="my_jax"):
    backend: ClassVar[ArrayBackend | str] = ArrayBackend.JAX
```

Engines or parameters that accept arbitrary Array-API arrays can keep the default `ArrayBackend.ANY`. When `Simulator` runs, it converts parameter values once at the producer-to-engine boundary; matching backend payloads and `ArrayBackend.ANY` consumers retain their exact array reference without host memory copying or tracer disruption.

### Custom Array Backend Registration

Third-party packages and plugins can register custom array backends (such as CuPy or Dask) in two ways:

1. **Programmatic Registration**:
   ```python
   from flepimop2._utils._array import register_array_backend

   register_array_backend(
       name="cupy",
       target="cupy",
       coerce=lambda val: cp.asarray(val),
   )
   ```

2. **Entry Points in `pyproject.toml`**:
   ```toml
   [project.entry-points."flepimop2.array_backends"]
   cupy = "my_cupy_plugin:get_cupy_namespace"
   ```

### Wrapped Script Hooks (`WrapperEngine` and `WrapperSystem`)

A `WrapperSystem` script must define `stepper(time, state, ...)`, with those exact first two argument names accepting positional values. Remaining argument names describe model parameters; naming the runtime inputs `t` and `y` would incorrectly request model parameters with those names. Wrapper construction and `flepimop2 check` report this signature error before parameter lookup. Positional-only `time` and `state` are also supported.

User scripts wrapped by `WrapperEngine` or `WrapperSystem` can declare custom backend attributes directly in their script file:

- `ARRAY_BACKEND = "jax"`: Tells `WrapperEngine` to expect JAX inputs.
- `coerce_array = lambda val: ...`: Defines a custom coercion callable that is automatically registered with the backend registry.

### Output Seam

When simulations finish, `Simulator` automatically converts non-NumPy output arrays to standard host NumPy arrays (`np.float64`) using `coerce_to_host()` before passing them to persistence backends like `CsvBackend` or `ParquetBackend`.

## Summary

Custom engines and systems are simple to implement once you know the required hooks. Keep the interfaces small and explicit, and let `flepimop2` handle construction and validation.

- Systems must inherit from `SystemABC` and supply a stepper (via `PrivateAttr` + `model_post_init`) as well as required attributes `module` and `state_change`. A system that needs the configured axes before the engine validates it can override the optional `set_axes` hook.
- Engines must inherit from `EngineABC`, advertise their `backend` (`ClassVar[ArrayBackend | str]`), and supply a runner function compatible with `SystemProtocol` (via `PrivateAttr` + `model_post_init`) as well as the required `module` attribute and the optional `validate_system` hook.
- Wrapped scripts can dynamically specify `ARRAY_BACKEND` and `coerce_array`.
- Both use `model_post_init` for any initialization logic that runs after Pydantic has validated configuration fields.
- Neither requires a `build(...)` function - Pydantic's `model_validate` handles configuration-driven construction.
