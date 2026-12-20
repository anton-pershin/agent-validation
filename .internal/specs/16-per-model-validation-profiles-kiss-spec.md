## Per-model validation profiles

### 1. Requirement analysis

- **R1. Profile configuration.** Add optional `fixed_solution_overrides` with default `""`. Validate its shell-free syntax when loading a profile. Include it in normalized configuration, JSON Schema, discovery responses, and configuration hashes.
- **R2. Fixed-option protection.** Reject caller attempts to set fixed options before run allocation. Cover `--option value`, `--option=value`, boolean negations such as `--no-thinking`, and abbreviated long options that could otherwise select a fixed option. Return HTTP `400` or CLI status 1 without creating a run directory.
- **R3. Effective invocation.** Construct the ordered argument template as fixed arguments followed by non-fixed caller arguments. Apply existing repeat substitution afterward and execute the resulting vector directly without a shell. Preserve existing behavior for profiles without fixed arguments.
- **R4. Run evidence.** Retain caller overrides, fixed overrides in the resolved configuration, and the complete ordered `effective_solution_arguments` template in `run.json`. Preserve repeat numbers in planned episode records. Apply existing credential redaction to all retained argument fields.
- **R5. Qwen3.5 reference profile.** Add fixed arguments to `appworld` for `openai:qwen/qwen3.5-9b`, automatic output mode, enabled thinking, temperature `0.6`, top-p `0.95`, top-k `20`, min-p `0`, presence penalty `0`, repetition penalty `1.0`, and 1024 maximum output tokens.
- **R6. Qwen3.6 completion profile.** Register `appworld_qwen3_6_27b` with `openai:qwen3.6-27b` and otherwise identical fixed arguments, AppWorld tasks, population, criteria, resources, and instructions. Each profile plans 630 episodes. Only the profile name and model identifier differ.
- **R7. Partial validation.** Allow complete partial configurations to change fixed arguments. Apply the same conflict rules to the resulting configuration. Partial results remain diagnostic and cannot certify acceptance.
- **R8. Compatibility and documentation.** Update the README and solution interface. Leave PDDL invocation, benchmark behavior, VM/AC calculations, result schemas, and existing acceptance thresholds unchanged.

Expected behavior variants:

- **B1. Profiles without fixed arguments.** Retain their current invocation.
- **B2. Fixed arguments only.** Reach every episode unchanged.
- **B3. Non-fixed caller arguments.** Follow fixed arguments, including correct repeat substitution.
- **B4. Fixed-option conflicts.** Exact, negated, and abbreviated forms fail before run creation.
- **B5. Malformed arguments.** Fixed arguments fail profile/configuration validation; malformed caller arguments retain existing request-error behavior.
- **B6. Diagnostic model changes.** Complete partial configurations may select another model without changing either registered profile.
- **B7. Profile evidence.** Both AppWorld profiles expose their fixed settings through discovery and retain them in run evidence.

### 2. Tests

- **T1. Configuration contract.** Load profiles with and without fixed overrides. Assert the default empty value, normalized discovery content, required JSON Schema field, and distinct configuration hashes for distinct fixed arguments. Covers R1, B1, and B7.
- **T2. Argument-resolution units.** Verify exact, equals-form, boolean-negation, and abbreviation conflicts. Verify malformed fixed and caller arguments. Verify that unrelated non-fixed options remain accepted. Covers R1–R3, B4, and B5.
- **T3. Pre-allocation API failures.** Exercise conflicting full and partial requests through CLI and HTTP. Assert CLI status 1 or HTTP `400` and prove that no run directory is allocated. Covers R2, R7, and B4.
- **T4. Effective command construction.** Assert fixed-only commands, fixed-plus-caller ordering, separate and embedded repeat substitution, direct argv execution, and unchanged behavior without fixed arguments. Covers R3 and B1–B3.
- **T5. Run evidence and redaction.** Execute a local scripted solution with fixed and caller arguments. Inspect `run.json` for the resolved fixed configuration, original caller overrides, and exact effective argument template. Check repeat reconstruction and verify that synthetic credential values are redacted everywhere. Covers R4 and B2–B3.
- **T6. Registered AppWorld profiles.** Load both profiles and assert their exact model arguments and 630-episode populations. Assert that tasks, instructions, criteria, thresholds, resources, and all other fixed arguments are identical. Verify that only the profile name and model identifier differ. Covers R5–R6 and B7.
- **T7. Partial model selection.** Submit a complete modified `appworld` configuration with another model. Assert diagnostic scope, unchanged registered-profile hashes, and conflict rejection when the caller also supplies that model option. Covers R7 and B6.
- **T8. Regression and documentation.** Run the complete test suite, Ruff, and whitespace checks. Verify README and solution-interface examples, unchanged PDDL behavior, and unchanged metric/criterion results. Covers R8.

No real model provider is needed for these tests.

### 3. High-level solution design

Implementation repository:

https://github.com/anton-pershin/agent-validation

The change affects profile configuration, request validation, solution-command construction, run evidence, and AppWorld profile files. Benchmark execution, protocols, metrics, criteria, and result schemas remain unchanged.

High-level design:

```mermaid
flowchart TD
  subgraph Presentation[Presentation layer]
    CLI[Full and partial CLI]
    HTTP[Configuration and validation HTTP API]
  end

  subgraph Orchestration[Evaluation orchestration layer]
    Request[Request and registered-base resolver]
    Config[Configuration and schema validator]
    Resolver[Solution argument resolver]
    Runner[Evaluation run coordinator]
    Episode[Episode executor]
  end

  subgraph Integration[Integration and persistence layer]
    Solution[Solution checkout and launcher]
    Store[Run manifest and artifact store]
  end

  subgraph Evaluation[Evaluation and metric layer]
    Records[Episode record collector]
    Metrics[Metric and criterion calculator]
  end

  CLI --> Request
  HTTP --> Request
  Request --> Config
  Config -->|fixed arguments| Resolver
  Request -->|caller arguments| Resolver
  Resolver -->|request error| HTTP
  Resolver -->|effective argument template| Runner
  Runner -->|initialize manifest| Store
  Runner -->|checkout revision| Solution
  Runner --> Episode
  Episode -->|resolved argv| Solution
  Episode --> Records
  Records --> Store
  Store --> Metrics

  classDef modified fill:#fff2cc,stroke:#d6b656,color:#000000
  classDef created fill:#d9ead3,stroke:#38761d,color:#000000
  class Config,Runner,Solution,Store modified
  class Resolver created
```

Component changes:

- `config.py`: add `ValidationProfile.fixed_solution_overrides` as a string defaulting to `""`. Existing normalization and hashing then include it without special handling.
- `solution_arguments.py`: add a small reusable resolver. It will reuse the existing shell-free parser, identify protected long options, reject exact, negated, and abbreviated conflicts, and return the ordered effective argument template.
- `application.py`: resolve arguments before allocating `RunStore`. Return the existing request error for malformed or conflicting arguments. Pass the valid template to the run manifest and solution provisioning.
- `contracts.py`: add `RunManifest.effective_solution_arguments` as a list of strings.
- `provisioning.py`: retain the effective template and apply existing repeat substitution when constructing each episode's direct argument vector.
- `storage.py` and `security.py`: extend existing redaction to argument lists without changing redaction behavior for existing fields.
- `config/profiles/appworld.yaml`: add the Qwen3.5 fixed arguments.
- `config/profiles/appworld_qwen3_6_27b.yaml`: add the identical AppWorld configuration with its own profile name and Qwen3.6 model argument.
- `README.md` and `docs/solution-interface.md`: document fixed arguments, conflicts, per-model profile selection, evidence, and diagnostic partial changes.

Argument-resolution flow:

```mermaid
flowchart TD
  Fixed[fixed_solution_overrides] --> Parse[Shell-free parsing]
  Caller[solution_overrides] --> Parse
  Parse --> Protect[Fixed-option protection]
  Protect -->|malformed or conflicting| Reject[HTTP 400 or CLI status 1; no run]
  Protect -->|valid| Template[Fixed argv followed by caller argv]
  Template --> Manifest[Retain effective argument template]
  Template --> Repeat[Apply episode repeat substitution]
  Repeat --> Launch[Direct solution argv without shell]

  classDef modified fill:#fff2cc,stroke:#d6b656,color:#000000
  classDef created fill:#d9ead3,stroke:#38761d,color:#000000
  class Parse,Repeat,Launch modified
  class Protect,Template,Manifest created
```

The implementation will follow TDD: write the focused failing tests first, then implement the configuration, resolver, invocation, and evidence changes. No full model-backed validation is required for this validator change.
