## Inspect a complete saved script

The game writes its scripts as Python files under
`%USERPROFILE%\AppData\LocalLow\TheFarmerWasReplaced\TheFarmerWasReplaced\Saves`.
From the repository root, select the save folder and create a local snapshot:

```powershell
$save = "$env:USERPROFILE\AppData\LocalLow\TheFarmerWasReplaced\TheFarmerWasReplaced\Saves\Save0"
python -m cassandra.environments.farmer_source $save artifacts/farmer/source/main-snapshot.py
```

The command copies the on-disk version of `main.py` and reports its line count
and SHA-256. Use `--script other.py` for another script and a fresh destination
for each snapshot. Open the snapshot in any text editor.

## Read the game rules

```powershell
python -m cassandra.environments.farmer_rules
```

This command emits the item catalog, crop requirements, and core mechanics as
JSON. The entries summarize the installed game's generated `__builtins__.py`.
Use `planting_blockers()` from the same module to check a proposed planting
action against observed ground, occupancy, cost, and inventory. A clear
preflight still requires checking the actual return from `plant()`.

`build_farmer_execution_cycle(executor, observe_planting)` in
`cassandra.environments.farmer_execution` adds the catalog to action requests.
For an action with type `plant`, set `metadata["entity"]` to the canonical game
name, such as `Entities.Pumpkin`. The observation callback supplies the target
tile state, current cost, and inventory. A blocked action records its reasons and
stops before the executor is called. The live game adapter must supply this
structured evidence before a planting action can reach an executor.

### Check one live tile

Use an existing save with the required language features and game APIs
unlocked. A fresh save rejects the first assignment until `Variables` is
unlocked. The probe also needs access to `get_cost()`, the selected crop,
the tile and inventory queries, and `quick_print()`.

Generate a read-only probe for the crop you want to check:

```powershell
python -m cassandra.environments.farmer_probe Entities.Carrot
```

Run the printed code in a separate in-game script while the drone is on the
target tile. Copy the resulting `CASSANDRA_PLANT|` line from the output page to
a text file and evaluate that fresh capture:

```powershell
python -m cassandra.environments.farmer_probe Entities.Carrot --output artifacts/farmer/carrot-probe.txt
```

The probe uses `get_cost()` and `num_items()` for the exact amounts the game
reports. The inventory bar can help cross-check the reading at a glance.

### Verify one carrot planting

After the probe passes on the target tile, generate the one-shot script:

```powershell
python -m cassandra.environments.farmer_probe Entities.Carrot --plant-once
```

Run it once in a separate in-game script. It rechecks the current tile and cost
before calling `plant()` and prints a `CASSANDRA_PLANT_RESULT|` line. Verify the
new output with:

```powershell
python -m cassandra.environments.farmer_probe Entities.Carrot --plant-once --output $gameOutput
```

Set `$gameOutput` to the game's `output.txt` or a fresh capture of its output.
Success requires both a successful `plant()` call and an observed carrot.

Give each new probe or planting trial a fresh run ID to avoid accepting output
from an older run. For example, generate and check a planting trial like this:

```powershell
$runId = [guid]::NewGuid().ToString("N")
python -m cassandra.environments.farmer_probe Entities.Carrot --plant-once --run-id $runId
# Run the generated script once in the game before verification.
python -m cassandra.environments.farmer_probe Entities.Carrot --plant-once --run-id $runId --output $gameOutput
```

Use the original log or retain its terminating newline when copying a tagged
record. The verifier ignores output belonging to other run IDs.

Live validation covered a blocked carrot probe on occupied grassland, an allowed
probe on empty soil, and a planting whose return value and observed tile both
confirmed a carrot.

## Record and compare carrot runs

Generate a read-only probe, run the printed code once in a separate game
script, then save the evidence before the next script replaces the log.

```powershell
$gameOutput = "$env:USERPROFILE\AppData\LocalLow\TheFarmerWasReplaced\TheFarmerWasReplaced\output.txt"
$first = [guid]::NewGuid().ToString("N")
python -m cassandra.environments.farmer_runs source $first
# Run the printed probe in the game.
python -m cassandra.environments.farmer_runs record $first $gameOutput
$second = [guid]::NewGuid().ToString("N")
python -m cassandra.environments.farmer_runs source $second
# Run the second probe in the game.
python -m cassandra.environments.farmer_runs record $second $gameOutput
python -m cassandra.environments.farmer_runs compare $first $second
```

For a supervised carrot trial after checking the tile, append `--trial` to
both source and record with a fresh ID. Running that generated script can
plant one carrot. It prints the probe and result together. Preflight is
reconstructed from the probe. The outcome comes from the game result.
The game script checks conditions again before planting, so the observed
outcome can legitimately differ from the reconstructed preflight.

The recorder rejects duplicate evidence and existing IDs. It saves schema
version 1 JSON files in the Git-ignored `artifacts/farmer/runs` directory
on a filesystem supporting hard links. Each file retains the matching tagged
lines, structured observation, decision, outcome and UTC recording time.
Keep these files locally and review their contents before sharing.

Comparison validates both records against their saved evidence and the
current planting rules. It rejects incomplete, unversioned or unsupported
records. An empty object (`{}`) means the observations, preflight decisions,
blockers, outcomes and resulting tiles match. Only changed fields appear.
Run IDs, recording times and evidence text are excluded from the differences.

Automated tests use synthetic game output. In the supervised
[Farmer Trial 001](../farmer/experiment.md#live-results), Cassandra reconstructed
and compared six live schema v1 records. The guarded script planted on empty
soil and reported a block on occupied soil. Independent follow-up probes
confirmed a carrot after each intervention. Hay and wood each decreased by
512 after planting and showed no net change after the block.

For this comparison, use a fresh read-only probe after each intervention.
Compare its `occupant` and `inventory` with the trial's initial observation.
A probe-only record has no `tile_after` measurement. A blocked result describes
the guard outcome without independently counting calls to `plant()`.
