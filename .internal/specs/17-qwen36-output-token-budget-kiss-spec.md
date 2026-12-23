## Qwen3.6 output-token budget

### 1. Requirement analysis

The Qwen3.6 full run recorded 66 stops caused by `OutputTokenLimitExceeded` at 1024 tokens. An isolated partial diagnostic with 2048 tokens removed all six selected token-limit stops and produced three successes; the remaining stops were two request timeouts and one connection error. Later compact-discovery diagnostics left one hard task that stopped at 2048 tokens but succeeded at 4096 tokens on the same solution revision. The 18-task stop cohort at 4096 tokens completed 17 episodes, produced 14 successes, and had one residual stop. These are partial diagnostics, not full-population acceptance results.

Requirements:

- **R1. Registered generation setting.** Set `appworld_qwen3_6_27b`'s fixed `--max-output-tokens` value to 4096, superseding the original 1024 value and intermediate 2048 candidate. Preserve its model, output mode, thinking setting, sampling parameters, tasks, repeats, criteria, thresholds, resources, and instructions.
- **R2. Reference profile stability.** Keep the `appworld` Qwen3.5 reference profile at 1024 tokens and otherwise unchanged.
- **R3. Discovery and invocation.** Expose 4096 through normalized profile configuration and configuration discovery. Include it in the configuration hash and effective solution arguments through existing mechanisms. Continue to reject conflicting caller overrides for this fixed option.
- **R4. Validation-spec consistency.** Update `.internal/validation-spec.md` so its registered `appworld_qwen3_6_27b` argument string exactly mirrors the YAML. Do not change validation metrics, acceptance criteria, result schemas, or benchmark behavior.
- **R5. Evidence.** Run configuration tests and the complete validator suite. A model-backed run using this profile must retain 4096 in `run.json` and the effective solution arguments. That run belongs to the selected solution's acceptance evidence; this profile revision alone does not assert a task-success threshold.

Expected behavior variants:

- **B1. Full validation.** The unchanged registered Qwen3.6 profile supplies 4096 to every episode.
- **B2. Configuration discovery.** The profile configuration and JSON-derived representations expose 4096 without operational secrets.
- **B3. Fixed-option conflict.** A caller attempt to override `--max-output-tokens` outside a complete partial configuration retains the existing request-error behavior.
- **B4. Partial diagnostic.** A complete partial configuration may still select another token budget without modifying the registered profile.
- **B5. Qwen3.5 reference.** The reference profile continues to supply 1024.

### 2. Tests

- **T1. Registered profile regression.** Modify the existing AppWorld profile test to assert 4096 for Qwen3.6 and 1024 for Qwen3.5, with every other fixed argument and all non-model profile settings unchanged. Demonstrate the Qwen3.6 assertion RED before editing the YAML. Covers R1, R2, and B5.
- **T2. Discovery and fixed-option behavior.** Existing configuration discovery, hash, fixed-option conflict, and partial-configuration tests remain green. Assert the discovered Qwen3.6 fixed argument string contains 4096. Covers R3, B1–B4.
- **T3. Specification mirror.** Compare the validation-spec argument string and loaded YAML value in a focused test or an explicit repository check. Run whitespace checks and the complete test suite plus Ruff. Covers R4.
- **T4. Model-backed evidence.** Inspect the selected model-backed run's `run.json` for the registered profile name, 4096 in resolved fixed arguments, and 4096 in every effective solution argument template. Retain the run ID and artifact directory in the solution PR and validation history. Covers R5 and B1.

No validator production-code change is required.

### 3. High-level solution design

Implementation repository:

https://github.com/anton-pershin/agent-validation — management and implementation repository.

The revision changes configuration and its specification only. Existing configuration loading, discovery, argument resolution, execution, and evidence components require no modification.

```mermaid
flowchart TD
  subgraph Presentation[Presentation layer]
    Discovery[Profile configuration discovery]
  end
  subgraph Orchestration[Evaluation orchestration layer]
    Config[Registered YAML configuration - modified]
    Resolver[Fixed-option and argument resolver]
    Runner[Evaluation run coordinator]
  end
  subgraph Integration[Integration and persistence layer]
    Manifest[Run manifest and effective arguments]
    Solution[Solution launcher]
  end

  Config --> Discovery
  Config --> Resolver
  Resolver --> Runner
  Runner --> Manifest
  Runner --> Solution

  classDef modified fill:#fff2cc,stroke:#d6b656,color:#000000
  class Config modified
```

The registered value changes through this flow:

```mermaid
flowchart LR
  YAML[appworld_qwen3_6_27b.yaml: 4096] --> Load[Existing profile loader]
  Load --> Discover[Existing discovery and hash]
  Load --> Fixed[Existing fixed argument resolver]
  Fixed --> Episodes[Every episode receives 4096]
  Episodes --> Evidence[Existing run.json evidence]

  classDef modified fill:#fff2cc,stroke:#d6b656,color:#000000
  class YAML modified
```

This is intentionally a one-value configuration revision with specification and regression-test updates. It does not introduce retries, timeout changes, new profile machinery, or model-specific logic in the validator.
