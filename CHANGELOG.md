# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Documentation

- Replace issue and pull-request breadcrumbs in guides and API docstrings with
  current behavior, named interfaces and explicit limitations.

### Added

- Added opt-in parallel process execution to `ShellJob` with `execution: parallel`, implementing the local subprocess execution requested in [#375](https://github.com/ACCIDDA/flepimop2/issues/375) while preserving the default serial submission path. Independent steps run concurrently with dependency ordering, a configurable `max_workers` limit (default: the smaller of 4 and the CPU affinity count, with a host CPU count fallback), failure handling, and worker cleanup on cancellation. Parallel runs report elapsed start/end events for each step and total execution time; parallel plan dispatch also reports total dispatch time to stderr. Plans fail fast: the first observed failure cancels running process groups and leaves pending steps unstarted; when multiple failures are observed in one poll, launch order determines which is reported. Child output may interleave, and steps have no execution timeout (completion is polled every 50 ms). Size workers against both per-step threads and peak memory; configure `OMP_NUM_THREADS`/`MKL_NUM_THREADS` and other library thread pools as needed (see the `ShellJob` docstring). Parallel execution requires POSIX and blocking mode (`detach: false`, selected automatically when omitted).
- Add an illustrated provider-role table and editable TikZ schematic to the
  external-provider tutorial, with source/export checks in documentation builds.
- Added static array-backend advertisement for engines and parameters, a single
  producer-to-engine conversion seam, and continuously exercised NumPy/JAX
  cross-backend simulation tests. See [#275](https://github.com/ACCIDDA/flepimop2/issues/275).
- Switched runtime namespace discovery to `array-api-compat`, including raw
  PyTorch tensors without eager optional-backend imports, while preserving
  same-backend identity at the producer-to-engine boundary. See
  [#345](https://github.com/ACCIDDA/flepimop2/issues/345).
- Promoted project scaffolding to a pluggable `pattern` module namespace (`PatternABC` and the bundled `flepimop2.pattern.copy`) and added the `flepimop2 pattern` command, so custom project sources/templates can plug in. See [#250](https://github.com/ACCIDDA/flepimop2/issues/250).
- Added local zip and tar archives as sources for the bundled `copy` pattern. See [#322](https://github.com/ACCIDDA/flepimop2/issues/322).
- Process steps can declare upstream steps with `depends`, and `flepimop2 process` now runs a step's dependencies first, in dependency order. Unknown references, self-dependencies, and cycles are rejected before anything executes. A step may report its target as already present via `ProcessABC.is_satisfied()`, which makes a re-run a no-op; `-f`/`--force` runs the requested step anyway, and repeating it (`-ff`) forces that step's dependencies too. See [#323](https://github.com/ACCIDDA/flepimop2/issues/323).
- Added scheduler-independent `ProcessPlan` construction via `ProcessCommand.build_plan()` for dependency-aware execution. The `JobABC.submit_plan()` interface and `supports_plan` capability flag allow backends to schedule individual process steps and their dependencies, with a default template implementation delegating to `JobABC._submit_step()`. Job backends support a configurable `execution` mode (`serial` by default, or `parallel`). Parallel execution requires a plan-capable backend, while serial execution preserves monolithic `submit()` behavior. For detached execution on backends lacking native detached dependency support (`supports_detached_plan = False`), the CLI automatically falls back to monolithic `submit()`. The `-nd`/`--no-deps` option executes individual steps without rerunning their dependencies. See [#341](https://github.com/ACCIDDA/flepimop2/issues/341), [#375](https://github.com/ACCIDDA/flepimop2/issues/375), and [#379](https://github.com/ACCIDDA/flepimop2/pull/379).
- Added `flepimop2 check` and `flepimop2.check.check_configuration`, which validate a whole configuration without running it: each simulate target is built, every requested parameter is checked for configuration and requested shape, and each process step's validation hook runs. All issues are reported together as `ValidationIssue`s. See [#25](https://github.com/ACCIDDA/flepimop2/issues/25).

### Changed

- Bumped development and runtime dependencies in the minor group (including array-api-compat 1.16, pydantic 2.14, mkdocs-material 9.8, pandas 3.1, pytest 9.2, and Ruff 0.17), updating mkdocstrings compatibility and type annotations. See [#377](https://github.com/ACCIDDA/flepimop2/pull/377).
- Simplified the README and documentation introduction to describe provider roles
  and the records needed to reproduce a campaign. See [#362](https://github.com/ACCIDDA/flepimop2/pull/362).
- Bumped development and runtime dependencies in the minor group (including Ruff 0.16 and mypy 2.3), updating Ruff configuration and type annotations for compatibility. See [#354](https://github.com/ACCIDDA/flepimop2/pull/354).
- Generalized system state, system stepper time parameter (to standard
  `float`), evaluation-time grid (`times`), engine result, simulator result,
  and backend-save/read contracts to backend-neutral protocols. See
  [#343](https://github.com/ACCIDDA/flepimop2/issues/343).
- `BackendABC`'s contract now explicitly includes `model_state` and `axes` in
  both `_save()` and `_read()`, with `BackendABC.save()` and `BackendABC.read()`
  forwarding them directly without runtime signature reflection. In `read()`,
  `model_state` and `axes` act as the first-class state and coordinate projection
  filter (eliminating separate untyped `filters`). Added `.select()` and `.filter()`
  helpers to `Axis`, `AxisCollection`, and `ModelStateSpecification` for concise
  coordinate subsetting. `CsvBackend` uses this context to save and read self-describing,
  tidy long-format CSV datasets with dimension coordinate metadata (`_TaggedArray`)
  and selective state/axis filtering. `Simulator.run` passes save context through.
  See [#378](https://github.com/ACCIDDA/flepimop2/pull/378).

### Deprecated

- ...

### Removed

- ...

### Fixed

- Diagnose combined shell-process executable/script commands during validation and execution while preserving executable paths and PATH entries with spaces. Updated shipped shell-process examples to put script paths in `args`. See [#365](https://github.com/ACCIDDA/flepimop2/issues/365).
- Diagnose wrapper steppers whose first two positional arguments are not named `time` and `state` before those names reach model-parameter lookup. See [#366](https://github.com/ACCIDDA/flepimop2/issues/366).
- Preserve existing NumPy axis-grid calculations and typed NumPy stepper adapters while generalizing array contracts; resolve concrete JAX implementation classes to the public JAX namespace. See [#343](https://github.com/ACCIDDA/flepimop2/issues/343).

- Preserved declared argument boundaries for shell processes and made dry runs render shell-safe commands without executing child processes. See [#334](https://github.com/ACCIDDA/flepimop2/issues/334).
- Kept the template-versus-documentation quickstart drift check active in
  clean-wheel validation by copying its documentation fixture into the
  isolated test environment. See [#346](https://github.com/ACCIDDA/flepimop2/issues/346).
- Updated the package validation tooling to accept Core Metadata 2.5 distributions. See [#336](https://github.com/ACCIDDA/flepimop2/issues/336).
- Wrapper engines and systems whose `script` is also importable as a package module now use that module instead of executing a second, unregistered copy. Two copies had separate module-level state, so settings or caches changed through the package import never reached the running wrapper. Standalone scripts load as before. See [#339](https://github.com/ACCIDDA/flepimop2/issues/339).


### Security

- ...

## [0.3.0] - 2026-06-11

### Added

- Introduced the axis concept as a way to represent aligned shapes across parameters, systems, etc. Added two kinds of axes, categorical and continuous, to represent different kinds of dimensions. Also added an `axes` top level key to the `ConfigurationModel` so users can provide these axes via configuration and `flepimop2.axis` module for realizing & manipulating axes from configuration. See [#147](https://github.com/ACCIDDA/flepimop2/issues/147).
- Added ways to specify shape for parameters based on `axes` by changing `ParameterABC.sample` to return a `ParameterValue` that contains both the underlying value as a numpy array as well as shape metadata, and is easily extensible to other metadata and underlying value types in the future. Also added `ModelStateSpecification`, `ParameterRequest` types for systems to advertise their underlying state and request parameters to comply with said state specification. See [#115](https://github.com/ACCIDDA/flepimop2/issues/115), [#133](https://github.com/ACCIDDA/flepimop2/issues/133).
- Added help text for CLI arguments that are formatted similarly to click's default formatting for options.
- Added optional shorthand module configuration support across all module namespaces, allowing config values such as `fixed(0.3)` for modules that implement `from_shorthand`. See [#14](https://github.com/ACCIDDA/flepimop2/issues/14).
- Added `ConfigurationModel/ModuleBase.patch` method to merge configurations together along with corresponding `flepimop2 patch` CLI for users to utilizing patching via the command line as well as YAML formatting. See [#51](https://github.com/ACCIDDA/flepimop2/issues/51), [#52](https://github.com/ACCIDDA/flepimop2/issues/52), [#289](https://github.com/ACCIDDA/flepimop2/pull/289).
- Introduced the `JobABC` to execute CLI commands in separate environments along with corresponding "jobs" top level key in configuration and the `ShellJob` module to run a CLI in a subprocess. Job modules can be utilized by end users via the `flepimop2 job` CLI. See [#276](https://github.com/ACCIDDA/flepimop2/issues/276), [#277](https://github.com/ACCIDDA/flepimop2/issues/277), [#278](https://github.com/ACCIDDA/flepimop2/issues/278), [#280](https://github.com/ACCIDDA/flepimop2/issues/280).
- Added a public modules, `flepimop2.cli` and `flepimop2.yaml`, moved from a private modules.
- Added a private caching mechanism to store intermediate results that can be later pulled from for user convenience. See [#293](https://github.com/ACCIDDA/flepimop2/issues/293).
- Added `flepimop2 job list/status` CLI commands to inspect job results. See [#298](https://github.com/ACCIDDA/flepimop2/issues/298).

### Changed

- Updated CLI commands to return consistent exit codes based on the kind of failure. See [#17](https://github.com/ACCIDDA/flepimop2/issues/17).
- Added a default search order for CLI commands with the `CONFIG` argument making providing a file manually not required for typical/small project usage. See [#245](https://github.com/ACCIDDA/flepimop2/issues/245).
- Removed implicit default module selection from module builders. Backend, engine, parameter, process, scenario, and system configs must now declare their module explicitly or use shorthand syntax.
- Simplified `ScenarioABC` to use `module_namespace="scenario"` so scenario modules can use the same module-name shortcut mechanism as the other ABCs. Follow up to [#216](https://github.com/ACCIDDA/flepimop2/pull/216).
- Updated documentation guides to provide `.zip` bundles of their files overlaid on the project skeleton template making demos easier to run. See [#246](https://github.com/ACCIDDA/flepimop2/issues/246).

### Removed

- The non-`pydantic` approach to defining custom modules. See [#257](https://github.com/ACCIDDA/flepimop2/issues/257).

### Fixed

- Restored `parameter: value` syntax (i.e. `pi: 3.14`) for specifying scalar parameters directly as floats/ints in the configuration file. See [#100](https://github.com/ACCIDDA/flepimop2/issues/100).
- Fixed bug where `flepimop2 --version` would show 0.1.0, now corrected to show the version from `flepimop2` installed. See [#266](https://github.com/ACCIDDA/flepimop2/issues/266).
- Loosened `ParameterValue.value` to any Array-API-compliant array (`numpy.ndarray`, `jax.Array`, etc.) by retyping the field via a new `flepimop2.typing.Array` `Protocol` and removing the unconditional `np.asarray(..., dtype=np.float64)` cast in `__post_init__`. Producers are responsible for handing in the correct dtype, which `mypy` already enforces; consumers that require NumPy now coerce explicitly at the engine boundary. Non-numeric Array-API dtypes (e.g. NumPy string/object arrays) are rejected at `ParameterValue` construction via `__array_namespace__().isdtype(..., "numeric")` (with a `dtype.kind` fallback), addressing review feedback on the breadth of the `Array` protocol. This unblocks engine-level `jax.vmap` / `jit` / inference workflows. See [#270](https://github.com/ACCIDDA/flepimop2/issues/270).

## [0.2.0] - 2026-04-28

### Added

- Added repository citation metadata via `CITATION.cff` and generated documentation for citing `flepimop2`. See [#136](https://github.com/ACCIDDA/flepimop2/issues/136).
- Added a dedicated installation guide that documents `pip install flepimop2`, `uv add flepimop2`, and how to declare `flepimop2` as a dependency in another project. See [#89](https://github.com/ACCIDDA/flepimop2/issues/89), [#144](https://github.com/ACCIDDA/flepimop2/issues/144).
- Added a new vaccination campaign scenario-grid guide with linked reproducible assets (`SIRHD_vax_scenario_grid.yml`, three postprocessing scripts, and corresponding rendered figures) under `docs/examples/vaccination-campaign-scenario-grid/`. See [#198](https://github.com/ACCIDDA/flepimop2/issues/198).
- Updated documentation quick start and getting-started guides with new assets to align with the guides and highlight the capabilities of `flepimop2` to new users.
- Improved the vaccination campaign scenario grid example documentation for clarity and step-by-step guidance; updated the example config for accuracy. (docs/feature-vaccination-campaign-scenario-grid)

### Changed

- Added `flepimop2-op-system`, `flepimop2-op-engine`, `matplotlib`, `pandas` to the default `environment.yaml` generated by `flepimop2 skeleton` CLI as well as pinned the python version to 3.13.

## [0.1.0] - 2026-04-20

### Added

- Initialized `flepimop2`.
- Added documentation using `mkdocs` that includes API/CLI reference as well as reusing `CHANGELOG.md` and `CONTRIBUTING.md` where appropriate.
- Added basic configuration models to parse and serialize configuration files. These are contained in the `flepimop2.configuration` module.
- Added core simulation infrastructure including engines (machinery to evolve a model) and systems (descriptions of model changes). These are contained in the `flepimop2.engine/system/backend` modules.
- Added the ability to execute auxiliary commands in the context of `flepimop2` with the `flepimop2 process` CLI backed by the `flepimop.process` module.
- Converted `flepimop2` to a PEP420 implicit namespace package so external providers can inject themselves into the `flepimop2` namespace. This allows users to reference modules by name only and then `flepimop2` will resolve the kind of module based on its location in a configuration file. See [#45](https://github.com/ACCIDDA/flepimop2/issues/45).
- Added `flepimop2.abcs` as a convenient re-export of ABCs/protocols for developer use. See [#85](https://github.com/ACCIDDA/flepimop2/issues/85).
- Made parameters modular, similar to backends/engines/processes/systems, to allow external packages to provide their own parameter types. See [#75](https://github.com/ACCIDDA/flepimop2/issues/75).
- Restricted the name of user defined backends/engines/parameters/processes/systems to comply with the custom `IdentifierString` type.
- Added a new `flepimop2 skeleton` CLI command for scaffolding a project repository. See [#84](https://github.com/ACCIDDA/flepimop2/issues/84).
- Added `flepimop.testing` with functionality for integration testing, both for `flepimop2` itself and for external provider packages. See [#107](https://github.com/ACCIDDA/flepimop2/issues/107).
- Added a parent class, `ModuleABC`, for all customizable modules that sets a required `module` attribute and provides infrastructure for non-standardized properties information. Also extended said infrastructure to allow for standardized property information for `SystemABC`. See [#113](https://github.com/ACCIDDA/flepimop2/issues/113), [#126](https://github.com/ACCIDDA/flepimop2/issues/126), [#129](https://github.com/ACCIDDA/flepimop2/discussions/129).
- Add "binding" to `SystemABC` objects to convert fully generic signature to a simulation needs-specific signature.
- Refactor `SystemABC` type approach to binding (and fix knock on mypy typing issues, circular dependency issues). Briefly, a `SystemABC` implementation now only needs to provide `_bind_impl` which fixes (or not) parameters in the system. This update adds another internal implementation (`AdapterSystem`) for directly creating a system from locally `def`d function (vs `WrapperSystem` which reads from a file).
- Added infrastructure for submitting package to PyPI. See [#123](https://github.com/ACCIDDA/flepimop2/issues/123), [#142](https://github.com/ACCIDDA/flepimop2/issues/142), [#195](https://github.com/ACCIDDA/flepimop2/issues/195), [#196](https://github.com/ACCIDDA/flepimop2/issues/196).
- Modules can now declare their name via the `module` keyword argument to class declaration to simplify naming for developers. See [#88](https://github.com/ACCIDDA/flepimop2/issues/88).
- Introduce `ScenarioABC` type to capture parameter scenarios.

### Changed

- The simulate command now resolves initial conditions from the system's `initial_state` option (a symbolic state→parameter mapping) when available, falling back to the legacy `s0`/`i0`/`r0` convention. See [#225](https://github.com/ACCIDDA/flepimop2/issues/225).
- Updated the documentation quick start integration test to use the same configuration file as the documentation homepage to ensure the two stay in sync. See [#185](https://github.com/ACCIDDA/flepimop2/issues/185).
