<h1 align="center">
  <img src="docs/branding/cassandra.svg" width="100%" alt="Cassandra — Behavioral AI Research Framework by Stage One Cloud">
</h1>

<p align="center">
  <a href="LICENSE"><img src="docs/branding/license.svg" alt="License: Apache 2.0"></a>
  <a href="INSTALL.md"><img src="docs/branding/python.svg" alt="Verified Python version: 3.12.10"></a>
  <a href="INSTALL.md#optional-integrations"><img src="docs/branding/ollama.svg" alt="Ollama: optional"></a>
  <a href="#offline-software-verification"><img src="docs/branding/tests.svg" alt="Regression baseline: 263 passed at 1ee1d00"></a>
</p>

<p align="center">
  <a href="#getting-started"><strong>Get started</strong></a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#verified-research-findings">Research findings</a> ·
  <a href="#privacy-and-security-by-design">Privacy</a> ·
  <a href="#contributions-and-licensing">Contribute</a>
</p>

---

Cassandra is an open-source behavioral AI research framework developed by **Stage One Cloud**. It gives researchers a way to vary what a model can observe, what context it receives and how its proposed actions are checked. Developers can inspect the evidence behind each trial, including failures.

Cassandra currently supports repeatable model experiments and supervised interaction with a programming game. You can run the default observation command and the regression suite without a model service or a game installation.

## Core research question

> **How much of an AI system's capability comes from the model itself, and how much comes from the architecture surrounding it?**

One way to investigate this question is to hold the model and task constant, change one part of the surrounding software, and compare outcomes. For example, does adding an example to a prompt improve accuracy? Does checking the environment before an action prevent avoidable failures?

## Architecture

Cassandra separates desktop observation, action selection and supervised game trials. **Solid arrows** show implemented steps, including manual steps labeled in the diagram. **Dashed arrows** show proposed connections. The three workflows do not currently run as an autonomous loop.

```mermaid
flowchart TD
    subgraph Desktop["Desktop observation"]
        A["Operator selects sensors"] --> B["Observe and normalize"]
        B -->|Persistence enabled| C["Compare two saved observations"]
        C --> D["Evaluate changes with rules"]
        D --> E["Behavioral memory and episodes"]
    end

    subgraph Actions["Planning and execution"]
        F["Caller supplies objectives and a plan"] --> G["Select objective and pending action"]
        G --> H["Build request with supplied observation"]
        H --> I{"Preflight allows action?"}
        I -->|Blocked| J["Record blockers in result"]
        I -->|Allowed or no check configured| K["Call configured executor"]
        K --> L["Return action result"]
    end

    subgraph Farmer["Supervised Farmer experiment"]
        M["Generate probe or guarded trial script"] --> N["Human reviews and starts script"]
        N --> O["Game reports tile and costs, plus outcome for trials"]
        O --> P["Validate environmental feedback"]
        P --> Q["Record and compare tagged runs"]
    end

    E -.->|Proposed plan adaptation| G
    L -.->|Proposed script handoff| N
    P -.->|Proposed automatic replanning| G
```

Human authorization in the Farmer workflow comes from the operator reviewing and running the script. The general execution interface does not enforce a universal approval step.

## Current capabilities

| Component | Implemented behavior |
| --- | --- |
| [Observation](cassandra/observation/) | Collect time and optional desktop signals. A separate vision interpreter extracts visible text, counters, screen elements and uncertainty from images. |
| [Evaluation](cassandra/evaluation/) and [memory](cassandra/memory/behavior/) | Detect window, document and unsaved-state changes. Group events into timelines and episodes for later analysis. |
| [Experiments](cassandra/experiments/) and [planning](cassandra/planner/) | Store missions, instructions and run state. Select objectives by priority and the first pending action in a supplied plan. |
| [Execution](cassandra/execution/) | Build a request, apply optional preflight checks and dispatch one action to a configured executor. A model response alone cannot confirm an environmental effect. |
| [Research harness](cassandra/research/) | Repeat trials, retain raw responses, inspect incomplete runs, resume interrupted work and score saved vision results offline. |

**Ollama is optional.** Cassandra includes adapters for text generation, image interpretation and research trials. Live requests need a reachable service and an appropriate model. The harness accepts alternative inference and parsing functions. Equivalent behavior across providers has not been verified.

## Experimental methodology

1. **Define the comparison.** Specify inputs, expected answers, conditions and repeat counts before running trials. Keep other variables fixed where possible.
2. **Preserve the evidence.** Save configuration and prompts, fingerprint input images and store raw model responses before parsing. Keep the original input images available for replication.
3. **Account for every trial.** Report wrong answers, transport errors, invalid responses and incomplete trials separately. Vision accuracy uses successfully parsed trials as its denominator.
4. **Check the outcome independently.** Score saved responses against expected answers. For an environmental action, compare the reported result with the observed state.

The [color benchmark manifest](experiments/vision-colors/manifest.json) provides a small reproducible example. The [research harness notes](RESEARCH_HANDOFF.md) describe storage and recovery behavior.

## Experiment 001 — The Farmer Was Replaced

The [long-term mission](experiments/farmer/experiment.md) is to build and maintain a sustainable farm at the largest possible scale. The game lets researchers study how a model might revise code in response to feedback. The first supervised trial focused on a single action.

**Can Cassandra determine whether a carrot can be planted and verify the outcome?**

A probe reads the ground, tile occupant, current planting cost and inventory. Cassandra checks those observations against planting rules. An operator can then review and start a one-shot script that checks conditions again before calling `plant()`.

The [Farmer recorder](cassandra/environments/farmer_runs.py) keeps the initial decision separate from the game result because conditions can change. It checks run IDs, rejects duplicate records and validates saved evidence before comparison. The [operator guide](experiments/the-farmer-was-replaced/README.md) distinguishes read-only probes from scripts that can change a save.

## Verified research findings

### Live model benchmark

On December 11, 2026, `qwen3-vl:8b-instruct` evaluated four solid-color images twice per condition. The contextual prompt added a green example.

| Prompt condition | Correct | Failed or incomplete |
| --- | ---: | ---: |
| Control | 8/8 | 0 |
| Contextual | 8/8 | 0 |

Both conditions reached the maximum score. This [baseline](VISION_BENCHMARK_HANDOFF.md#run-the-color-baseline) showed no measurable advantage for the added example on these inputs. It cannot establish reliable interpretation of complex game screens.

### Supervised live game trial

In [Farmer Trial 001](experiments/farmer/experiment.md#live-results), an operator ran the guarded script on empty soil and again with a carrot present. The first run planted a carrot. The guard blocked the second intervention. Separate read-only probes confirmed a carrot after each run. Hay and wood each fell by 512 after planting and stayed unchanged across the blocked intervention.

Cassandra reconstructed and compared six live schema v1 records. These findings cover one supervised carrot trial. Repeated trials and other crops remain untested in this workflow.

### Offline software verification

**263 regression tests passed** at the `1ee1d00` distribution baseline on Windows x64 with CPython 3.12.10. The suite uses synthetic evidence and mocks. It does not run a live model or control the game.

## Privacy and security by design

By default, `python -m cassandra` observes **only time**, keeps the observation in memory and prints a status summary. It does not read saved history, capture desktop content or contact a model.

| Explicit option | What it enables |
| --- | --- |
| `--clipboard` | Read clipboard text. |
| `--window-title` | Read the foreground window title, handle and bounds. |
| `--screenshot` | Capture every display. Requires `--persist` because the sensor writes a PNG. |
| `--persist` | Save observations locally and use saved history for evaluation and behavioral memory. |
| `--show-details` | Print raw observation and evaluation details, potentially including earlier activity. |

Use sensitive sensors only with permission. Local records are unencrypted and have no automatic expiration. Git ignore rules help prevent accidental staging but do not restrict access. Separate research commands can send prompts and images to the configured service and retain raw responses locally. Review [data retention and capture controls](ARCHITECTURE.md#observation-privacy-and-retention) before using sensitive inputs.

## Getting started

The verified installation target is **Windows x64 with 64-bit CPython 3.12.10**. From the repository root in PowerShell, choose an unused virtual environment directory.

```powershell
py -3.12 -m venv .venv
$python = ".\.venv\Scripts\python.exe"
& $python -m pip install --only-binary=:all: --require-hashes -r requirements.txt
& $python -m pip check
& $python -B -m cassandra
```

Expect one successful time sensor. See [INSTALL.md](INSTALL.md) for the development environment, regression tests, filesystem requirements and optional integrations.

## Current limitations

- Callers supply plans. Autonomous gameplay, iterative code repair and learning from stored episodes have not been demonstrated.
- Visual counter readings can lose scale when a game abbreviates quantities. Use direct game queries for affordability checks.
- The benchmark covers one model and a small synthetic task. It cannot establish general intelligence or predict performance across environments.
- Other platforms and Python versions remain unverified. Atomic research and Farmer record publication requires filesystem support for hard links.

## Development roadmap

The following are proposed research steps.

- Repeat tagged Farmer trials under supervision and compare recorded decisions with actual outcomes.
- Test visual readings against game-reported quantities, including abbreviated units.
- Compare models and prompt conditions on harder tasks with predefined success and failure criteria.
- Evaluate whether access to previous episodes improves a model's next proposed action while retaining human review.

## Contributions and licensing

Contributions are welcome. For a bug report, include the revision, platform, reproduction steps and expected outcome. For an experiment, describe the controls, human interventions, success criteria and failures. Prefer synthetic fixtures and remove private observations, credentials and service addresses before sharing.

Cassandra is licensed under the [Apache License 2.0](LICENSE) (`Apache-2.0`). See [NOTICE](NOTICE) for attribution and third-party scope. Game content, dependencies and model weights remain subject to their respective licenses.

## Stage One Cloud

Cassandra is developed by **Stage One Cloud**. Copyright 2026 Stage One Cloud.
