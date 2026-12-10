# Online mapping study

Independent oTree 6.0.15 study alongside `stimulus-pre-test`.

## Design

Choose one of 15 session configurations, one for each unordered pair of Focus, Mental Effort (Cognitive Load), Mental Fatigue, Relaxation, Stress, and Drowsiness.

Each participant completes one state at a time. The starting state is randomly chosen for the session and alternates between consecutive participants. Each state has five randomly ordered acoustic blocks for pitch, brightness, roughness, noisiness, and pulse frequency. Each block presents the low and high endpoints in randomized order against the shared reference assigned 100. The schedule is snapshotted when the session is created.

There are 20 endpoint estimates per participant (two states × five dimensions × two endpoints), two unmarked reference-repeat comparisons, and two spoken attention checks. The reference repeat is inserted after a randomly chosen acoustic block 2–4 of each state. The interactive Instructions page introduces the first state and guides participants through two example estimates and an understanding question. Comparison pages include two playback buttons, the assigned reference value and the participant response.

## Local demo

For combined recruitment, select **Balanced study · three state pairs**. The default pairs are Focus + Mental Workload, Focus + Relaxation, and Mental Workload + Relaxation. Each pair is presented in both orders. To use different pairs, set `balanced_state_pairs` when creating the session or set a deployment default via `MAPPING_BALANCED_STATE_PAIRS`. Enter three comma-separated pairs using `+` between the keys `focus`, `workload`, `mental_fatigue`, `relaxation`, `stress`, and `drowsiness`. After the headphone check, each participant is assigned to one of the least-filled combinations of pair and order, with random tie-breaking. The standard export records the assignment in `participant.assigned_state_order`.

From `main-study`, using its Python environment:

```powershell
$env:MAPPING_DEMO_AUDIO = '1'
Remove-Item Env:MAPPING_DEMO_MANIFEST -ErrorAction SilentlyContinue
& .\.venv\Scripts\python.exe -c 'from otree.main import execute_from_command_line; execute_from_command_line()' devserver_inner 8001
```

Open http://127.0.0.1:8001 and choose a pair. Demo mode is a server launch setting, so the same 15 pairs are available in demo and collection. Create new sessions for this revision and keep older-design exports separate. The Python entry point avoids relying on the Windows `otree.exe` wrapper.

The Resonant Body demo uses the 11 existing standard endpoint MP3s. Run `prepare_resonant_demo.py PATH_TO_ENDPOINT_CSV` to recreate its catalog and audio from the saved batch CSV and sidecar. This catalog is available only in demo mode. Omit `MAPPING_DEMO_MANIFEST` to use the final Resonant Body Drone WAVs from V2, including the half-strength brightness tilt on added noise.

For a fresh installation, create `.venv` and install `requirements.txt`. Use `prepare_demo.py` to generate the original draft audio only if needed. Five-level catalogs supply their two extreme levels and the shared reference. Preserve audio files referenced by earlier sessions.

## Exports and analysis

Use **Data → mapping custom export**. Standard oTree app-long and combined-wide exports are also supported. Trial records include the pair ID, the pair’s configuration index (`treatment_order`), the actual presentation order (`state_order`), current state, stimulus metadata, playback counts and response timing. Presented endpoint indices are 0 (low) and 2 (high). Analyze one manifest and data type at a time. Older-design data stays separate.

The default analysis requires both spoken checks, a response of exactly 100 on the reference repeat for the relevant state, and two valid endpoint estimates for each state × acoustic mapping. Reference checks are reported separately in the dashboard and `reference-checks.csv`. The analysis reports the signed log ratio of high to low responses and a two-point log-log slope for positive physical endpoints. Direction is descriptive. The optional reference sensitivity fit adds the assigned value of 100. A zero physical endpoint supports the response contrast but has no log-log slope.

```powershell
& .\.venv\Scripts\python.exe mock_data.py --participants 120 --seed 42
& .\.venv\Scripts\python.exe mock_data.py --pair focus stress --output outputs/mock-focus-stress.csv
& .\.venv\Scripts\python.exe analysis.py outputs/mock-reference-check-trials.csv --output outputs/mock-reference-check-analysis
& .\.venv\Scripts\python.exe dashboard.py
```

The dashboard runs at http://127.0.0.1:8767. Its mock example covers all 15 pairs. Simulations write CSV fixtures without writing to the collection database.

## Collection readiness and verification

Collection is the default when `MAPPING_DEMO_AUDIO` is unset. It requires an approved stimulus manifest after the pre-test and listening QA. Supply a common reference and the approved endpoints for every dimension. Update units, definitions, values, IDs, filenames and SHA-256 checksums. Preserve audio files used by previous sessions.

The spoken checks use the Microsoft Zira US-English voice at a slower speed. The participant-facing privacy wording, initial listening comprehension check, and playback-duration tracking remain in [TODO.md](TODO.md). Online deployment and Prolific integration remain pending. Before recruitment, configure the supported oTree host with `OTREE_ADMIN_PASSWORD`, `OTREE_SECRET_KEY`, `OTREE_AUTH_LEVEL=STUDY`, and `OTREE_PRODUCTION=1`, and manually test listening, reconnects, and target browsers.

```powershell
& .\.venv\Scripts\python.exe -m unittest discover -s tests -v
& .\.venv\Scripts\python.exe tests/run_bots.py
```

The bot runner exercises all 15 pairs in isolated workspaces, using in-memory databases. It compares the results from the three supported CSV formats. Listening quality requires a separate manual check.

The research brief used Walker (2002), DOI 10.1037/1076-898X.8.4.211, and Axon, Goldsmith & Creese (2018), DOI 10.21743/jaes.2018.0057, as methodological background.

The equipment check requires headphones. Participants need at least three correct answers in the four stereo loudness rounds. The Huggins Pitch round is scored independently. In Prolific, set a separate Incompatible device path and enter its code in `prolific_incompatible_device_code` (or set `MAPPING_PROLIFIC_INCOMPATIBLE_DEVICE_CODE` as a deployment default). Configure the regular completion, no-headphones, and no-consent codes separately.
