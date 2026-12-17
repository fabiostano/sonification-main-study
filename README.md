# Online mapping study

Independent oTree 6.0.15 study alongside `stimulus-pre-test`.

## Design

The initial study uses Focus and Stress with `amb_1` as the base sound. The volume check and practice examples use the Resonant Body Drone. Participants first hear `amb_1` in the rating task. The 15 fixed-pair configurations cover every unordered pair of Focus, Mental Workload, Mental Fatigue, Relaxation, Stress, and Drowsiness.

Each participant completes one state at a time. Both state orders are used. Each state has five randomly ordered acoustic blocks for pitch, brightness, roughness, noisiness, and pulse frequency. Each block presents the low and high endpoints in randomized order against the shared reference assigned 100. The stimulus manifest is snapshotted when the session is created.

Each participant makes 20 endpoint estimates (two states × five dimensions × two endpoints) and two unmarked repeats of the low-pitch comparison (one per state). Each state includes a marked comparison attention check with identical sounds and an instruction to enter 500. The spoken attention check uses “river.” Each post-state questionnaire includes a marked instruction to select 1. The Instructions page introduces the first state and uses one practice round to teach the playback and estimate controls.

## Local demo

For Focus and Stress, select **Balanced study**. For the Relaxation recruitment round, select **Balanced study (Relaxation)**. It assigns Focus + Relaxation and Stress + Relaxation in both orders. After each participant passes the headphone check, oTree assigns them to a combination with the fewest assignments in that session and breaks ties randomly. The standard export records the order in `participant.assigned_state_order`. The admin report shows assigned and completed counts per order.

To configure other combinations, set `balanced_state_pairs` when creating the session. Enter one to three distinct comma-separated pairs using `+` between the keys `focus`, `workload`, `mental_fatigue`, `relaxation`, `stress`, and `drowsiness`. `MAPPING_BALANCED_STATE_PAIRS` overrides the host default for **Balanced study**.

From `main-study`, using its Python environment:

```powershell
$env:MAPPING_DEMO_AUDIO = '1'
Remove-Item Env:MAPPING_DEMO_MANIFEST -ErrorAction SilentlyContinue
& .\.venv\Scripts\python.exe -c 'from otree.main import execute_from_command_line; execute_from_command_line()' devserver_inner 8001
```

Open http://127.0.0.1:8001 and choose the balanced configuration for the recruitment round. The fixed-pair configurations are also available in demo and collection. Create new sessions for this revision and keep older-design exports separate. The Python entry point avoids relying on the Windows `otree.exe` wrapper.

The default catalog uses the 11 `amb_1` WAVs from the V2 pre-test, including the half-strength brightness tilt on added noise. The pitch parameter records the frequency multiplier applied to the original recording. To use the historical Resonant Body demo, run `prepare_resonant_demo.py PATH_TO_ENDPOINT_CSV` to recreate its catalog and audio, then set `MAPPING_DEMO_MANIFEST` to `stimuli-resonant-demo.json` in demo mode.

For a fresh installation, create `.venv` and install `requirements.txt`. Use `prepare_demo.py` to generate the original draft audio only if needed. Five-level catalogs supply their two extreme levels and the shared reference. Preserve audio files referenced by earlier sessions.

## Exports and analysis

Use **Data → mapping custom export**. Standard oTree app-long and combined-wide exports are also supported. Trial records include the pair ID, the pair’s configuration index (`treatment_order`), the actual presentation order (`state_order`), current state, stimulus metadata, playback counts and response timing. Presented endpoint indices are 0 (low) and 2 (high). Analyze one manifest and data type at a time. Older-design data stays separate.

The default analysis requires passing the scheduled spoken checks and two valid endpoint estimates for each state × acoustic mapping. The comparison and questionnaire attention checks are exported for review. Low-pitch repeats are reported separately from the mapping fits. For older manifests that used a reference check, the default analysis also requires a response of exactly 100 on that check. The analysis reports the signed log ratio of high to low responses and a two-point log-log slope for positive physical endpoints. Direction is descriptive. The optional reference sensitivity fit adds the assigned value of 100. A zero physical endpoint supports the response contrast but has no log-log slope.

```powershell
& .\.venv\Scripts\python.exe mock_data.py --participants 120 --seed 42
& .\.venv\Scripts\python.exe mock_data.py --pair focus stress --output outputs/mock-focus-stress.csv
& .\.venv\Scripts\python.exe analysis.py outputs/mock-reference-check-trials.csv --output outputs/mock-reference-check-analysis
& .\.venv\Scripts\python.exe dashboard.py
```

The dashboard runs at http://127.0.0.1:8767. Its mock example covers all 15 pairs. Simulations write CSV fixtures without writing to the collection database.

## Collection readiness and verification

For an existing Heroku PostgreSQL database, deploy the updated `main-study-v3` branch. The `release` command adds the missing v3 rating and Prolific ID columns before the web process starts. It is safe to rerun and preserves recorded responses. Use the existing database to retain previous sessions.

Setup asks for the participant's 24-character Prolific ID after consent. It is required for collection and optional in demo mode. A valid oTree `participant_label` from the start link prefills the answer. The ID appears as `prolific_id` in the custom mapping export and as `participant.prolific_id` in the combined-wide export. When the start link provides no label, the entered ID also becomes the oTree participant label.

Collection is the default when `MAPPING_DEMO_AUDIO` is unset. It requires an approved stimulus manifest after the pre-test and listening QA. Supply a common reference and the approved endpoints for every dimension. Update units, definitions, values, IDs, filenames and SHA-256 checksums. Preserve audio files used by previous sessions.

The spoken checks use the Microsoft Zira US-English voice at a slower speed. The participant-facing privacy wording, initial listening comprehension check, and playback-duration tracking remain in [TODO.md](TODO.md). Before recruitment, configure the supported oTree host with `OTREE_ADMIN_PASSWORD`, `OTREE_SECRET_KEY`, `OTREE_AUTH_LEVEL=STUDY`, and `OTREE_PRODUCTION=1`, and manually test listening, reconnects, and target browsers.

```powershell
& .\.venv\Scripts\python.exe -m unittest discover -s tests -v
& .\.venv\Scripts\python.exe tests/run_bots.py
```

The bot runner exercises all 15 pairs in isolated workspaces, using in-memory databases. It compares the results from the three supported CSV formats. Listening quality requires a separate manual check.

The research brief used Walker (2002), DOI 10.1037/1076-898X.8.4.211, and Axon, Goldsmith & Creese (2018), DOI 10.21743/jaes.2018.0057, as methodological background.

The equipment check requires headphones. Participants need at least three correct answers in the four stereo loudness rounds. The Huggins Pitch round is scored independently. In Prolific, set a separate Incompatible device path and enter its code in `prolific_incompatible_device_code` (or set `MAPPING_PROLIFIC_INCOMPATIBLE_DEVICE_CODE` as a deployment default). Configure the regular completion, no-headphones, and no-consent codes separately.
