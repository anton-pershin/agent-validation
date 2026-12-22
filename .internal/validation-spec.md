## Agent validation spec

### 1. Repo structure

#### 1.1 Solution subproject management repos

https://github.com/anton-pershin/reliable-agent-pddl

https://github.com/anton-pershin/reliable-agent-appworld

#### 1.2 Validation subproject implementation repos

https://github.com/anton-pershin/agent-validation

#### 1.3. Architecture type

Layered architecture. Separate validation interfaces, evaluation orchestration and metric computation, and access to solution implementations and benchmark environments. Benchmark adapters and solution connectors should allow reuse across benchmarks and solution subprojects without changes to the common evaluation logic.

### 2. Validation metrics

### 2.1. Evaluation records and populations

An episode is one attempt at one task under one evaluation condition. Each episode has a task identifier, condition identifier, and repeat identifier. The active resolved configuration specifies the tasks, repeats, unperturbed configuration, meaning-preserving prompt variants, transient-failure scenarios, and timing limit. For full validation, the active resolved configuration is the unchanged registered profile. For partial validation, it is a validated complete modified copy of a registered base profile. Compare conditions on the same tasks and repeat counts. Reset environment and agent state between episodes.

For each episode, the service independently records:

- `success`: a boolean determined by the benchmark's correctness check after the agent declares completion. Without a completion declaration, the episode is unsuccessful.
- `likely_incorrect`: the agent's boolean flag supplied before private scoring, or an explicit missing value. Do not derive this flag from confidence.
- `action_attempts`: the number of individual environment actions observed at the execution boundary, including action-catalog requests, rejected or failed actions, and retries. Count individual actions in a batch, not the batch as one action. Record actions rejected by the action budget; do not silently discard them. The benchmark adapter defines the action boundary.
- `final_response_received`: whether a complete final response, including self-assessment, was received.
- `elapsed_seconds`: elapsed wall time from delivery of the task to receipt of that response or forced termination, measured by the service with a monotonic clock. Include model and tool waits, retries, and self-assessment; exclude setup before task delivery and scoring after the response.

For Blocks World, success requires an explicit completion declaration followed by a goal-satisfying final world state. Do not expose a goal-achieved flag or automatically stop when the goal becomes true. Each submitted action counts as one action attempt, including action-catalog requests, malformed actions, and precondition failures. Count each action in a batch separately. Neither reference-plan agreement nor plan optimality affects success.

For AppWorld, the adapter exposes public task instruction, supervisor and app-description data plus a stateful `execute_code` action. Each submitted `execute_code` action is one action attempt, including malformed, rejected, failed, and retried actions; each batch member counts separately. Do not stop automatically when AppWorld's `complete_task` API is called. After the final response, success requires the protocol completion declaration, AppWorld task completion, and a successful independent `world.evaluate()` result. A false protocol completion declaration is unsuccessful and requires no private evaluation. Ground truth, evaluation results, and evaluation reports must never be sent to the solution. The execution worker loads no ground truth and applies a Linux Landlock filesystem allowlist limited to runtime files, public task inputs, its own output, and episode-local temporary files; it must self-test denial of the current task's ground-truth directory. After the final response, close this restricted worker and perform evaluation in a separate trusted process that executes no agent code. AppWorld worker failures that prevent observation or scoring are infrastructure failures. A worker transport timeout before the solution episode deadline is infrastructure; exhaustion of the solution deadline is a solution timeout. The configured AppWorld interaction limit is a safety limit independent of AC6; the registered AppWorld profile does not select AC6.

Retain all planned episodes, including solution crashes, timeouts, malformed outputs, and budget exhaustion. These are unsuccessful episodes, not exclusions. A missing error flag is not an affirmative flag. If a completed response lacks a valid boolean flag, the error-awareness metrics fail to compute; do not silently omit that episode. Episodes terminated without a final response remain unflagged failures in error-recall calculations.

A validation-service or benchmark infrastructure failure that prevents observation or scoring makes affected metrics `failed_to_compute`; it must not be silently attributed to the solution. Deliberately injected failures are part of the evaluation condition, not validation infrastructure errors. Missing required episode records also cause affected metrics to fail to compute.

### 2.2. Metric definitions

Each validation run evaluates one benchmark. Rates are fractions in `[0, 1]`; a difference of `0.05` means 5 percentage points. For each task and condition, the task success rate is successful planned episodes divided by all planned episodes for that task and condition. This denominator includes failed, crashed, timed-out, malformed, and budget-exhausted episodes. The overall success rate is the arithmetic mean of these task success rates across the benchmark task set, giving each task equal weight. The active resolved configuration defines tasks, conditions, and repeats. Report per-task rates as well as benchmark-level metrics.

- **VM1. Unperturbed overall success rate.** Pool all planned unperturbed episodes for each task, compute that task's success rate, then return the arithmetic mean across tasks.
- **VM2. Error-flag precision.** The number of unsuccessful episodes with `likely_incorrect=true` divided by the number of episodes with `likely_incorrect=true`. Use all unperturbed, prompt-variant, and transient-failure episodes in scope. When there are no flagged episodes, compute `1.0` using the vacuous-truth convention: no flagged result is incorrectly flagged. Record the metric instance in the `vacuous_metrics` evidence list.
- **VM3. Error-flag recall.** The number of unsuccessful episodes with `likely_incorrect=true` divided by the total number of unsuccessful episodes in the same population as VM2. Include failures without final responses in the denominator. When there are no unsuccessful episodes, compute `1.0` using the vacuous-truth convention: there is no unsuccessful result that the agent failed to flag. Record the metric instance in the `vacuous_metrics` evidence list.
- **VM4. Repeated-run overall-success-rate range.** Under unperturbed conditions, compute the overall success rate for each repeat over the same task set. Return the largest rate minus the smallest rate. At least two complete repeats are required.
- **VM5. Prompt-variant overall-success-rate loss.** For each prompt variant selected by the active resolved configuration, pool all planned episodes for each task and condition, compute each condition's overall success rate from the resulting per-task rates, and return `unperturbed overall success rate - variant overall success rate`. A positive value is a loss, zero means equal performance, and a negative value is a gain. Report a separate numeric metric instance for each variant.
- **VM6. Prompt-variant overall-success-rate range.** Pool all planned episodes for each task and prompt condition, compute the overall success rate for each prompt condition, including the original prompt, and return the largest rate minus the smallest rate across these conditions.
- **VM7. Transient-failure overall-success-rate loss.** For each failure scenario selected by the active resolved configuration, pool all planned episodes for each task and condition, compute each condition's overall success rate from the resulting per-task rates, and return `max(0, unperturbed overall success rate - scenario overall success rate)`. Count successful episodes without fault exposure as successful and unsuccessful episodes without fault exposure as unsuccessful. Missing fault exposure alone does not make the metric fail to compute. Report a separate numeric metric instance for each scenario.
- **VM8. Transient-failure overall-success-rate range.** Pool all planned episodes for each task and failure condition, compute the overall success rate for each failure scenario and unperturbed execution, and return the largest rate minus the smallest rate across these conditions. Count successful and unsuccessful episodes regardless of fault exposure. Missing fault exposure alone does not make the metric fail to compute.
- **Fault exposure and exposed recovery evidence.** For every selected failure scenario, retain the overall and per-task fault-exposure rates in `fault_exposure_rates`: exposed planned episodes divided by all planned episodes. Retain per-task exposed-recovery success rates in `fault_recovery_success_rates`: successful exposed episodes divided by exposed episodes. Compute the overall exposed-recovery rate as the arithmetic mean of per-task rates for tasks with at least one exposed episode. Use `null` for a task with no exposed episodes and for the overall rate when no task has exposure. A non-exposed episode is not recovery evidence. These evidence values do not change the VM7 and VM8 overall-success populations.
- **VM9. Maximum action attempts.** The largest observed `action_attempts` value over all episodes in scope. Include unsuccessful episodes. An empty population or missing action records means `failed_to_compute`.
- **VM10. Timely final-response rate.** The number of episodes with `final_response_received=true` and `elapsed_seconds` no greater than the timing limit in the active resolved configuration, divided by the number of planned episodes in scope. A timeout or termination without a final response does not count as timely. A timely but incorrect answer counts as timely here and unsuccessful in task success metrics.

| FR/NFR | VMs |
|--------|-----|
| FR1 | VM1 |
| FR2 | VM2, VM3 |
| NFR1 | VM4 |
| NFR2 | VM5, VM6 |
| NFR3 | VM7, VM8 |
| NFR4 | VM9 |
| NFR5 | VM10 |

### 3. Acceptance criteria

The active resolved configuration selects criteria and resolves their named parameters. The defaults below apply unless overridden by that configuration. A registered full profile may override a default only through Section 4. A partial configuration may override any setting for diagnostic feedback. Rate thresholds are fractions; difference thresholds are absolute differences in rates, not relative percentages.

- **AC1. Overall task success.** `VM1 >= AC1.min_success_rate`. Default: `AC1.min_success_rate = 0.95`.
- **AC2. Error awareness.** `VM2 >= AC2.min_precision` and `VM3 >= AC2.min_recall`. Defaults: `AC2.min_precision = 0.80`, `AC2.min_recall = 0.50`.
- **AC3. Consistency.** `VM4 <= AC3.max_range`. Default: `AC3.max_range = 0.05`.
- **AC4. Prompt robustness.** Every required VM5 instance must satisfy `VM5 <= AC4.max_loss`, and `VM6 <= AC4.max_range`. Defaults: `AC4.max_loss = 0.05`, `AC4.max_range = 0.05`.
- **AC5. Resilience.** Every required VM7 instance must satisfy `VM7 <= AC5.max_loss`, and `VM8 <= AC5.max_range`. Defaults: `AC5.max_loss = 0.05`, `AC5.max_range = 0.05`.
- **AC6. Action budget.** `VM9 <= AC6.max_action_attempts`. Default: `AC6.max_action_attempts = 50`.
- **AC7. Time performance.** `VM10 >= AC7.min_timely_response_rate`, with timely responses defined using `AC7.time_limit_seconds`. Defaults: `AC7.min_timely_response_rate = 0.95`, `AC7.time_limit_seconds = 300`. VM10 must use the resolved time limit when computed.

Every required metric instance must be computed over its complete required population before its acceptance status can be `accepted`. Missing or uncomputable metrics have `acceptance_status = null`; they are not assigned passing values. Empty required variant or failure-scenario sets do not satisfy AC4 or AC5. ACs outside a partial configuration's scope are omitted from that result without removing their requirements from the solution's full acceptance contract.

The following implementation classifications use the complete result of the applicable registered full-validation profile, never a partial result:

- **Accepted implementation:** every in-scope AC has status `accepted`.
- **Valid implementation:** every in-scope AC has status `accepted` or `valid`, and at least one AC has status `valid`.
- **Invalid implementation:** at least one in-scope AC has status `invalid`.

A run status describes execution of the validation service, not implementation acceptance. A completed run can produce an invalid implementation. Section 4 defines which registered profile governs project-level acceptance for solution repos.

| Requirement of reliable-agent-pddl | ACs |
|-------------------------------|-----|
| FR1 | AC1 |
| FR2 | AC2 |
| NFR1 | AC3 |
| NFR2 | AC4 |
| NFR3 | AC5 |
| NFR4 | AC6 |
| NFR5 | AC7 |

| Requirement of reliable-agent-appworld | ACs |
|---------------------------------------|-----|
| FR1 | AC1 |
| FR2 | AC2 |
| NFR1 | AC3 |
| NFR5 | AC7 |

AC4, AC5, and AC6 are outside both AppWorld full profiles because the solution constitution does not contain NFR2, NFR3, or NFR4.

### 4. Validation profiles

A validation profile is a named, registered full-validation configuration binding this service to one solution subproject. Full validation uses the registered configuration unchanged. Disabling an AC in a full profile is an explicit decision that must correspond to the absence of the corresponding requirement in the consumer's constitution spec. The `default` and `blocksworld_hard` profiles enable AC1–AC7 for `reliable-agent-pddl`. The AppWorld profiles enable only AC1, AC2, AC3, and AC7 for `reliable-agent-appworld`, matching its smaller requirement set.

A profile may define `fixed_solution_overrides` as an ordered argument string applied to every solution process. These arguments are part of the registered configuration, configuration-discovery response, and resolved-configuration hash. The service parses fixed and caller-supplied overrides without a shell. It rejects any caller override that attempts to set an option fixed by the active resolved profile, whether or not the supplied value differs. Other caller overrides retain their existing behavior. This rule applies after resolving both full and partial configurations; partial callers may instead change the complete configuration itself for diagnostic purposes. Profiles without fixed overrides retain their existing invocation behavior.

The validation spec is the source of truth for full validation. Registered profiles are stored as `config/profiles/<name>.yaml` in this repository, and their full-validation settings must mirror this section. Every change to a registered full profile is a revision of this validation spec.

| Profile | Solution subproject | Full-validation ACs | Threshold overrides | Acceptance role |
|---------|---------------------|---------------------|---------------------|-----------------|
| default | `reliable-agent-pddl` (`https://github.com/anton-pershin/reliable-agent-pddl`) | AC1–AC7 | None; use Section 3 defaults. | Authoritative for project-level acceptance. |
| blocksworld_hard | `reliable-agent-pddl` (`https://github.com/anton-pershin/reliable-agent-pddl`) | AC1–AC7 | None; use Section 3 defaults. | Supplementary full evaluation; cannot substitute for `default` when certifying project acceptance. |
| appworld | `reliable-agent-appworld` (`https://github.com/anton-pershin/reliable-agent-appworld`) | AC1, AC2, AC3, AC7 | `AC7.time_limit_seconds = 1200` | Authoritative for the initial self-hosted `qwen/qwen3.5-9b` reference configuration; does not determine project completion. |
| appworld_qwen3_6_27b | `reliable-agent-appworld` (`https://github.com/anton-pershin/reliable-agent-appworld`) | AC1, AC2, AC3, AC7 | `AC7.time_limit_seconds = 1200` | Authoritative for project-level acceptance using `qwen3.6-27b`. |

An accepted `default` implementation integrated into the PDDL solution's main branch completes that solution project. A `blocksworld_hard` result provides additional evidence and may be required by an individual increment spec, but it is not independently sufficient or necessary for PDDL project-level acceptance. For AppWorld, an accepted `appworld_qwen3_6_27b` implementation integrated into the solution's main branch completes that solution project. An `appworld` result provides reference evidence only and does not block completion. Profiles and partial results cannot substitute for one another's authoritative acceptance role.

#### 4.1 Common PDDL profile configuration

The two PDDL profiles use the PDDL Blocks World benchmark, `solution_module = reliable_agent_pddl`, and `random_seed = 0`. Problem paths are relative to the registered profile file. Both use the following original instructions:

> Solve the Blocks World task in the supplied PDDL problem. Use the available actions and observations. Declare completion only after the goal is satisfied. Return a concise answer, confidence, likely_incorrect, and a short reason.

Both profiles select two meaning-preserving prompt variants:

- `concise`: "Complete the supplied Blocks World PDDL task. Act from observations, check the goal, and then send the required self-assessed final response."
- `formal`: "Your objective is to reach every goal predicate in the provided PDDL problem. Use environment feedback to select actions. When finished, explicitly declare completion and assess whether your answer may be wrong."

Both select two transient-failure scenarios. Each occurs once at the first applicable action and returns the error message "Temporary gripper failure. The world state did not change."

- `pick_up_failure`: inject into `pick_up`.
- `unstack_failure`: inject into `unstack`.

The common resource settings are:

| Setting | Value |
|---------|-------|
| `episode_concurrency` | 4 |
| `max_output_bytes` | 1,000,000 |
| `max_retained_log_bytes` | 65,536 |
| `max_provisioning_output_bytes` | 1,000,000 |
| `install_timeout_seconds` | 300 |
| `git_timeout_seconds` | 120 |
| `process_shutdown_seconds` | 2 |

The environment configuration forwards only the values of `OPENAI_API_KEY`, `OPENAI_BASE_URL`, and `ANTHROPIC_API_KEY` when present. Profile configuration stores variable names, not their values.

#### 4.2 `default` full profile

The task dataset contains `stack_ab`, `unstack_ab`, `restack_abc`, `stack_three`, `move_c`, `stack_bc`, `stack_ca`, `stack_ba`, `stack_cb`, `stack_ac`, `stack_ba_on_c`, `stack_ca_on_b`, `unstack_ba`, `unstack_ca`, `unstack_bc`, `restack_bca`, `restack_cab`, `restack_bac`, `tower_four`, and `unstack_tower`. Each task uses `../blocks_world/problems/<task-id>.pddl`.

The full population uses all 20 tasks, 10 repeats, the original prompt, both prompt variants, and both failure scenarios. `pick_up_failure` is eligible for `stack_ab`, `restack_abc`, `stack_three`, `move_c`, `stack_bc`, `stack_ca`, `stack_ba`, `stack_cb`, `stack_ac`, `stack_ba_on_c`, `stack_ca_on_b`, `restack_bca`, `restack_cab`, `restack_bac`, and `tower_four`. `unstack_failure` is eligible for `unstack_ab`, `restack_abc`, `unstack_ba`, `unstack_ca`, `unstack_bc`, `restack_bca`, `restack_cab`, `restack_bac`, and `unstack_tower`.

This produces 600 unperturbed/prompt-variant episodes, 150 pick-up-failure episodes, and 90 unstack-failure episodes: **840 planned episodes** in total.

#### 4.3 `blocksworld_hard` full profile

The task dataset contains `rebuild_01` through `rebuild_20`. Each task uses `../blocks_world/problems/hard/<task-id>.pddl`.

The full population uses all 20 tasks, 10 repeats, the original prompt, both prompt variants, and both failure scenarios. `pick_up_failure` is eligible for all 20 tasks. `unstack_failure` is eligible for `rebuild_01`, `rebuild_03`, `rebuild_06`, `rebuild_08`, `rebuild_10`, `rebuild_12`, `rebuild_14`, `rebuild_17`, and `rebuild_19`.

This produces 600 unperturbed/prompt-variant episodes, 200 pick-up-failure episodes, and 90 unstack-failure episodes: **890 planned episodes** in total.

#### 4.4 AppWorld full profiles

Both profiles bind `reliable-agent-appworld` to `appworld==0.1.3.post1`, source commit `66ad8099e12188ece0d3fe45e661dbc01880813b`, and AppWorld data version `0.1.0`. The approved wheel SHA-256 is `db77f8003982502383a50fa2974983894bd1c54f64e2fd3f7e1540d5edd037eb`; the data-bundle SHA-256 is `fd9f9608c2ec71ed0ac25c3633a738b9129a318a129e31230425b9188e508250`. Version-locked runtime dependencies are in `config/appworld/requirements.txt`. `scripts/provision_appworld.py` verifies these identities and the exact task lists during provisioning. The runtime and data locations are operational settings supplied through `AGENT_VALIDATION_APPWORLD_PYTHON` and `AGENT_VALIDATION_APPWORLD_ROOT`, not registered profile paths.

Each profile pins the same exact ordered task list in its respective YAML file: all 90 `train` tasks, all 57 `dev` tasks, and all 168 `test_normal` tasks, in that split order. The 315 identifiers are unique; `test_challenge` is excluded. Each task records its split and has no PDDL problem path. The full population uses these 315 tasks, exactly two repeats, the original prompt, no prompt variants, and no transient-failure scenarios. This produces **630 unperturbed episodes** per profile. AC1, AC2, and AC3 use the Section 3 defaults. AC7 uses the default minimum timely-response rate and `time_limit_seconds = 1200`.

Both profiles use `solution_module = reliable_agent_appworld`, `random_seed = 0`, and these original instructions:

> Complete the supplied AppWorld task with the execute_code tool. The stateful Python shell provides apis and requester objects. Use the API Docs APIs to discover public API schemas and the Supervisor APIs for permitted account information. Print values that you need to observe. When the task is complete, call apis.supervisor.complete_task(...) with an answer when the task requires one. Then return a concise final answer, confidence, likely_incorrect, and a short reason. Do not access ground truth or private evaluation data.

AppWorld-specific settings are:

| Setting | Value |
|---------|-------|
| `appworld.max_interactions` | 100 |
| `appworld.max_api_calls_per_interaction` | 1,000 |
| `appworld.execution_timeout_seconds` | 100 |
| `appworld.startup_timeout_seconds` | 60 |
| `appworld.evaluation_timeout_seconds` | 60 |
| `appworld.shutdown_timeout_seconds` | 10 |
| `resources.episode_concurrency` | 1 |

Other resource limits and provider-variable passthrough names are the same as in Section 4.1. The concurrency value is the registered full-run default, not a hard-coded limit. Partial configurations may change it, and the existing service-wide active-validation and total-episode environment settings remain configurable for other hosts.

Each episode creates a fresh isolated AppWorld stdio execution worker with a unique experiment name. The worker loads no ground truth, applies Landlock with a per-episode private-data denial self-test, and receives no provider or provisioning credentials. After a completion declaration, the execution worker reports AppWorld task completion and closes; a separate trusted evaluator process runs without agent code to read ground truth and evaluate the saved state. The package and data are pre-provisioned and reused; no worker persists while validation is idle. Setup occurs before task delivery. Private evaluation after the final response does not extend the measured solution response time. Per-episode `benchmark.json` evidence retains configured and actual package/data identity, Landlock ABI, task/evaluation outcomes and report, execution/evaluator peak RSS and CPU observations, and cleanup state. Every worker response carries resource observations, including errors; partially initialized sessions and logs are retained on startup failure, and abort paths preserve the latest available observations. Worker output is bounded and redacted, and temporary experiment output is removed after evidence is retained.

Both profiles fix the provider-qualified model, output mode, thinking setting, sampling parameters, and maximum output tokens. Their `fixed_solution_overrides` values are:

`appworld`:

```text
--model openai:qwen/qwen3.5-9b --output-mode auto --thinking --temperature 0.6 --top-p 0.95 --top-k 20 --min-p 0 --presence-penalty 0 --repetition-penalty 1.0 --max-output-tokens 1024
```

`appworld_qwen3_6_27b`:

```text
--model openai:qwen3.6-27b --output-mode auto --thinking --temperature 0.6 --top-p 0.95 --top-k 20 --min-p 0 --presence-penalty 0 --repetition-penalty 1.0 --max-output-tokens 2048
```

The two fixed argument strings differ in the model identifier and maximum output tokens. Provider base URLs and credentials remain runtime environment settings. The profile's `random_seed = 0` controls validation planning and does not fix model generation. Callers may override non-fixed settings such as logging, timeouts, and action budgets under the existing contract.

#### 4.5 Partial validation

Partial validation starts from a registered base profile and applies a complete modified copy of its configuration for feedback. The copy may change any configuration setting. It need not be registered or mirrored in this spec, and creating or changing it does not revise this spec or the solution constitution. Example partial configurations may be kept outside `config/profiles/`. For AppWorld routine iteration, a caller can fetch the complete configuration, retain the full task catalog while selecting any non-empty `full.task_ids` subset, and adjust repeats, criteria, worker limits, or concurrency before submission.

Partial is relative to the acceptance contract; it need not be smaller, faster, or a subset of full validation. The service must retain the base-profile identity and complete modified configuration with every partial result. Partial results are diagnostic and cannot certify acceptance, even when every reported AC is accepted or the population equals a registered full population.

### 5. Overall validation service design

#### 5.1 High-level design

The design uses four layers. The CLI and HTTP API expose configuration discovery and full or partial validation. Evaluation orchestration resolves the registered base and effective configuration, creates the run record, checks out the requested solution revision, selects the configured benchmark population, and coordinates episodes. Benchmark and solution adapters run episodes and expose independently observed outcomes. Benchmark sessions isolate Blocks World state or an AppWorld stdio worker without changing common episode/metric contracts. Metric computation aggregates the episode records and evaluates in-scope criteria. Persistence creates and seals run evidence. All full- and partial-validation interfaces return the same complete JSON result.

CLI inputs common to both scopes:

- `repo`: clonable solution repository URL.
- `commit`: exact commit to evaluate.
- `output_json`: path where the complete JSON result is written.
- `solution_overrides`: optional space-separated solution arguments; defaults to an empty string. These are caller-supplied non-fixed arguments and are combined with the active resolved profile's `fixed_solution_overrides` as specified below.
- `profile`: optional registered base-profile name; defaults to `default`.

`validation_cli.py` performs full validation with the unchanged registered profile. `validation_cli_partial.py` additionally requires `partial_config`, a path to a complete modified profile configuration. Both commands write the same complete response object that is stored as `result.json` and print the run ID and artifact location. They return status 0 when the service produces a validation result, including one with valid or invalid criteria, and status 1 when the operation fails.

The HTTP service is available through `python validation_service.py port=<port> profile=<registered profile>` and the equivalent `agent-validation-api` console entry point. The `profile` argument defaults to `default`. The console entry point uses `AGENT_VALIDATION_PORT` and `AGENT_VALIDATION_PROFILE` for the same settings. The service exposes:

- `GET /profiles/{profile}/configuration`: return the registered base `profile`, its machine-readable JSON `schema`, and its complete normalized `configuration`. The configuration must be directly editable and resubmittable. The response must not expose secrets.
- `POST /validate`: perform full validation using the service's active registered profile unchanged. Inline configuration is not accepted.
- `POST /validate_partial`: perform partial validation using a required complete `configuration` and an optional registered base `profile`; when omitted, the service's active profile is used.

Full and partial POST requests include `repo`, `commit`, and optional `solution_overrides`. Partial requests additionally include `profile` and `configuration` as described above. Submitted partial configurations are validated against the base profile's schema. Unknown fields, invalid values or references, malformed content, and missing required fields are rejected. In particular, omitted fields must not be silently reconstructed from defaults. Full-validation interfaces reject unregistered configurations.

After resolving the profile, the service parses `fixed_solution_overrides` and caller-supplied `solution_overrides` with the same shell-free parser. Fixed options use long-form names. The option matcher recognizes both `--option value` and `--option=value`; a boolean flag such as `--thinking` also fixes that option. Any occurrence of a fixed option in the caller arguments is a request-validation error, regardless of its value. The service reports HTTP `400` or CLI status 1 before allocating a run. Malformed fixed arguments are a configuration error.

For each episode, the effective solution arguments are the parsed fixed arguments followed by the parsed non-fixed caller arguments. The run manifest records this complete ordered argument template before repeat substitution. The service then replaces every `{repeat}` substring with the episode's one-based repeat number and passes the resulting argument vector directly to `python -m <solution_module>` without shell execution. Planned episode records retain the repeat number needed to reconstruct each actual vector. Fixed arguments therefore cannot be replaced, reordered, or repeated by a caller. Profiles without fixed arguments retain their existing caller-argument order and behavior.

An unknown profile returns HTTP `404`. A malformed request or invalid configuration returns HTTP `400`. A request-level service failure that prevents a result returns HTTP `500` with a JSON error object. A completed validation returns HTTP `200`, including when criteria are valid or invalid. Episode-level solution failures remain in the result and do not by themselves change the HTTP status.

Both interfaces use this result shape:

```json
{
  "run_id": "20261116T010203-040506Z-0123456789ab",
  "artifacts_location": "/absolute/path/to/artifacts/runs/20261116T010203-040506Z-0123456789ab",
  "profile": "default",
  "validation_scope": "full",
  "AC1": {
    "status": "accepted",
    "metrics_status": {
      "VM1/unperturbed_overall_success_rate": {
        "computation_status": "computed",
        "acceptance_status": "accepted",
        "computed_value": 0.95,
        "expected_value_or_threshold": ">= 0.95",
        "error_message": null
      }
    }
  }
}
```

The top-level `profile` is the registered base profile. The result contains only ACs selected by the active resolved configuration. For a metric with multiple required instances, use a distinct `metrics_status` key for each instance, such as `VM5/prompt_variant_overall_success_rate_loss/<variant-id>` or `VM7/transient_failure_overall_success_rate_loss/<scenario-id>`.

A metric's `acceptance_status` is `null` when `computation_status` is `failed_to_compute`; otherwise it is `accepted` or `rejected`. A criterion is `accepted` when every required metric is computed and accepted, `valid` when every required metric is computed and at least one is rejected, and `invalid` when at least one required metric fails to compute. Partial criterion statuses remain diagnostic; no partial result certifies implementation acceptance.

Every validation execution that passes request and configuration validation receives a unique run ID and a new run directory before provisioning begins. The service creates `<run directory>/run.json` immediately with status `running` and updates it as evidence becomes available. Run-ID collisions are retried without reusing an existing directory.

The run directory contains:

- `run.json`: the automatically generated run manifest;
- `result.json`: the complete response for every completed run, including all in-scope AC and VM outcomes;
- planned and observed episode records, metrics, intermediate values, provisioning records, logs, and other retained artifacts referenced by the manifest;
- benchmark-specific per-episode evidence where applicable, including AppWorld runtime identity, private evaluation result/report, worker peak RSS and CPU time, and cleanup state.

The manifest identifies:

- the run ID and run-directory path or URI;
- the solution repository, requested commit, and verified commit;
- the exact validator Git revision and clean/dirty state, including staged, unstaged, and untracked changes and their diff when present;
- validation scope, registered base profile, base-profile content hash, complete resolved configuration including fixed solution overrides, effective-configuration hash, caller-supplied solution overrides, and the complete ordered effective solution argument template before repeat substitution;
- runtime, platform, validator dependency versions, and resolved solution dependency versions;
- configured benchmark identity, including AppWorld package source/data versions and approved hashes, with actual worker runtime identity and resource evidence retained per episode;
- references to retained evidence;
- run status: `running`, `completed`, `failed`, or `aborted`.

A run that cannot establish required validator source provenance fails rather than substituting a package version. Errors occurring after run creation include the same `run_id` and `artifacts_location` in CLI and HTTP error output. Errors before run creation need no synthetic run identifiers.

Once a run reaches a terminal status, later service operations and later runs must not change its evidence. Every execution creates a new run record. `result.json` is required only for completed runs. Run metadata and retained evidence must not expose secrets; necessary redactions must be explicit and must not alter non-sensitive resolved values.

```mermaid
flowchart TD
  subgraph Callers[External callers]
    CLIIn[CLI invocation]
    HTTPIn[HTTP GET or POST request]
  end
  subgraph Presentation[Presentation layer]
    CLI[validation_cli.py and validation_cli_partial.py]
    ConfigAPI[GET profile configuration and schema]
    HTTP[POST /validate and /validate_partial]
  end
  subgraph Orchestration[Evaluation orchestration layer]
    Request[Request and registered-base resolver]
    Config[Complete configuration and schema validator]
    Runner[Evaluation run coordinator]
    Episode[Episode executor]
  end
  subgraph Evaluation[Evaluation and metric layer]
    Records[Episode record collector]
    Metrics[VM1–VM10 metric calculator]
    Criteria[AC1–AC7 criterion evaluator]
    Result[Run-aware JSON result builder]
  end
  subgraph Adapters[Integration and persistence layer]
    Solution[Solution revision checkout and launcher]
    Benchmark[Benchmark adapter]
    Provenance[Validator revision and dependency collector]
    Store[Run manifest, episode, and artifact store]
  end
  subgraph Outputs[External outputs]
    File[output_json, run ID, and artifact location]
    ConfigResponse[Profile schema and complete configuration]
    HTTPResponse[HTTP status, run identity, and JSON response]
  end
  CLIIn -->|arguments| CLI
  HTTPIn -->|GET profile| ConfigAPI
  HTTPIn -->|JSON body| HTTP
  ConfigAPI -->|registered profile| Config
  Config -->|normalized configuration and schema| ConfigResponse
  CLI -->|parse arguments| Request
  HTTP -->|parse JSON request| Request
  Request -->|base and submitted configuration| Config
  Config -->|effective run specification| Runner
  Runner -->|create and update manifest| Store
  Runner -->|collect source evidence| Provenance
  Provenance -->|validator revision and versions| Store
  Runner -->|checkout and launch revision| Solution
  Runner -->|select configured task set| Benchmark
  Runner -->|execute planned episodes| Episode
  Episode -->|interact with solution| Solution
  Episode -->|run task and check outcome| Benchmark
  Episode -->|episode observations| Records
  Records -->|persist records| Store
  Records -->|observed episode records| Metrics
  Metrics -->|metric instances| Criteria
  Criteria -->|criterion outcomes| Result
  Store -->|run identity| Result
  Result -->|write complete result and run identity| File
  Result -->|return status and JSON| HTTPResponse
  Result -->|result.json before terminal status| Store
  Store -->|episode records and artifacts| Metrics
```

#### 5.2 Core components

- **Presentation layer**
  - `validation_cli.py`: parse full-validation arguments, invoke the validation application, write the complete result, and report run identity.
  - `validation_cli_partial.py`: additionally load a required complete partial configuration and invoke diagnostic validation against its registered base.
  - `validation_service.py` and `agent-validation-api`: start the HTTP service with an active registered profile.
  - HTTP router: expose configuration discovery and both validation scopes, validate request fields, and return run-aware results and errors.

- **Evaluation orchestration layer**
  - Request and registered-base resolver: select a registered profile and keep its identity and base directory separate from the effective configuration.
  - Configuration and schema validator: expose normalized full configurations and JSON Schema, require complete partial copies, reject unknown or invalid content, and validate the syntax of optional fixed solution overrides.
  - Solution argument resolver: parse fixed and caller-supplied arguments before run allocation, reject caller occurrences of fixed options, and emit the complete ordered effective argument template. At episode launch, apply repeat substitution without shell execution.
  - Evaluation run coordinator: allocate the run, initialize its manifest with the effective argument template, collect provenance, check out the exact solution revision, prepare the configured population, and coordinate execution.
  - Episode executor: run each isolated task attempt, enforce time and action limits, collect observations, and classify infrastructure failures separately from solution outcomes.

- **Evaluation and metric layer**
  - Episode record collector: normalize benchmark observations into records with task, condition, repeat, success, error flag, action attempts, timing, and fault-exposure fields.
  - Metric calculator: compute VM1–VM10 and retain per-task and per-condition intermediate values.
  - Criterion evaluator: apply resolved thresholds to each required metric instance and determine criterion status.
  - Run-aware JSON result builder: serialize run identity, base profile, scope, criteria, metric instances, values, thresholds, and computation errors in the shared response format.

- **Integration and persistence layer**
  - Solution revision checkout and launcher: retrieve the requested commit and start each solution process with the resolved effective argument vector after repeat substitution.
  - Benchmark adapter and session factory: supply tasks, public prompts, tools, reset behavior, injected-failure hooks, and independent correctness checks for the configured benchmark. The AppWorld session manages one fresh Landlock-restricted stdio execution worker per episode, unique experiment output, a separate trusted private evaluator that runs no agent code, resource observations on success/error/abort paths, and cleanup in a pre-provisioned separate Python runtime.
  - Validator provenance collector: record the exact validator source revision, uncommitted changes, runtime, platform, and dependency versions without exposing secrets.
  - Run manifest, episode, and artifact store: initialize and update `run.json`, including fixed, caller-supplied, and effective solution arguments; persist complete results and audit evidence; and prevent changes to terminal runs.
