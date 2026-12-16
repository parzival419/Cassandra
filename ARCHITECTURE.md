# Cassandra Architecture

> **Project Goal**
>
> Cassandra is a behavior-based desktop observation framework. Its purpose is to collect structured evidence about a computer's current state so higher-level systems can reason, automate, or assist users without tightly coupling observation and decision-making.

---

# Current Architecture

```
                Cassandra
                     │
             Sensor Registry
                     │
          Observation Engine
                     │
              Observation Model
                     │
        Structured Observation Data
```

The Observation Engine coordinates independent sensors and produces a standardized Observation object.

Each sensor has a single responsibility and contributes one piece of evidence.

---

# Current Components

```
cassandra/
│
├── about.py
├── __main__.py
│
├── observation/
│   ├── engine.py
│   ├── models.py
│   └── sensors/
│       ├── base.py
│       ├── registry.py
│       ├── time.py
│       └── clipboard.py
│
├── planner/
├── memory/
├── evaluation/
└── environments/
```

---

# Observation Pipeline

```
Application Startup
        │
        ▼
Create Environment
        │
        ▼
Build Sensor Registry
        │
        ▼
Observation Engine
        │
        ▼
Execute Sensors
        │
        ▼
Collect Evidence
        │
        ▼
Create Observation Object
        │
        ▼
Return Structured Data
```

---

# Current Sensors

| Sensor | Purpose | Status |
|---------|---------|--------|
| TimeSensor | Collect UTC timestamp and timezone | ✅ Working |
| ClipboardSensor | Read clipboard text | Opt-in |
| WindowSensor | Read the active window title, handle and bounds | Opt-in |
| ScreenshotSensor | Save all displays as a PNG | Opt-in |

## Observation privacy and retention

`python -m cassandra` runs only the time sensor in memory. It prints a
status summary and neither reads previous observations nor saves new ones.
Flags apply to one invocation and can be combined.

| Option | Effect |
| --- | --- |
| `--clipboard` | Read current clipboard text, which may contain credentials. |
| `--window-title` | Collect active window details, including document names. |
| `--screenshot` | Capture every display. Requires `--persist` because the sensor writes a PNG. |
| `--persist` | Write observation JSON and use the latest two saved observations for evaluation and behavior history. Enables no additional sensors. |
| `--show-details` | Print the raw observation, including errors, and any evaluation and episode details. Previous records may appear in output. |

For example, `python -m cassandra --window-title --persist` tracks window
changes without printing titles. Only use sensitive sensors with permission.
Screenshots can include clipboard or window content visible on screen even
when those separate sensors are disabled.

From the working directory, Cassandra writes under `artifacts/` in
`observations/`, `screenshots/`, `timelines/` and `episodes/`. Saved
data is unencrypted and may include raw sensor values, paths and errors.
History can include earlier runs with different options. No automatic expiry
applies. Restrict access and manually remove unwanted captures, derived
records and terminal logs. Git ignore rules do not secure existing files.

These controls apply to the observation CLI. Direct sensor calls and
separate research commands retain their own storage behavior. Benchmark
runs may store prompts, endpoints and raw responses. Use trusted endpoints.
The Farmer utility in `experiments/the-farmer-was-replaced/automation/observation.py`
requires `--window-title --screenshot --persist` to search visible window
titles, reposition the game and save captures under the experiment's
`screenshots/` and `logs/observations/` directories. Its fallback can capture
overlapping windows. Use `--show-details` only in a private terminal.
The adjacent `window_controller.py` requires `--show-window-titles` to
enumerate and print visible window titles.

---

# Observation Object

Every observation follows the same schema.

```text
Observation
├── environment
├── visual
├── state
├── evidence
├── metadata
├── sensors
├── observation_id
└── timestamp
```

Because the schema is fixed, new sensors can be added without changing the overall structure.

---

# Project Status

| Component | Status |
|----------|--------|
| Framework Architecture | 🚧 In Progress |
| Application Startup | ✅ Working |
| Observation Engine | ✅ Working |
| Observation Model | ✅ Working |
| Sensor Framework | ✅ Working |
| Sensor Registry | ✅ Working |
| Time Sensor | ✅ Working |
| Clipboard Sensor | ✅ Working |
| Window Sensor | Opt-in |
| Screenshot Sensor | Opt-in |
| OCR Sensor | 📋 Planned |
| State Tracking | 📋 Planned |
| Replay System | 📋 Planned |
| Evaluation Engine | 📋 Planned |
| Planner | 📋 Planned |
| Memory System | 📋 Planned |

---

# Design Principles

Cassandra follows several architectural principles.

## Single Responsibility

Each sensor performs exactly one task.

```
ClipboardSensor
    ↓
Clipboard only
```

---

## Composition over Inheritance

The Observation Engine is composed of sensors rather than implementing sensor logic itself.

```
ObservationEngine
    ├── TimeSensor
    ├── ClipboardSensor
    └── ...
```

---

## Extensibility

Adding a new capability should require:

1. Create a new Sensor.
2. Register it.
3. Run Cassandra.

The Observation Engine should not require modification.

---

# Near-Term Roadmap

## Phase 1 – Observation

- ✅ Time Sensor
- ✅ Clipboard Sensor
- ✅ Window Sensor
- ✅ Screenshot Sensor
- ⬜ OCR Sensor

---

## Phase 2 – State Awareness

- Window tracking
- Application context
- State model
- Event history

---

## Phase 3 – Evaluation

- Rule engine
- Goal evaluation
- Task recognition
- Behavior analysis

---

## Phase 4 – Planning

- Action selection
- Planner
- Execution strategies
- Automation hooks

---

# Long-Term Vision

Cassandra is designed as an observation framework.

It answers one fundamental question:

> **What is happening on this computer right now?**

Higher-level systems—including planners, AI agents, automation engines, and research assistants—can build on this structured observation layer without being coupled to the underlying sensors.
