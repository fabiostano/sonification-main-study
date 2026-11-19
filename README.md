# Online mapping study

Independent oTree 6.0.15 study alongside `stimulus-pre-test`. One cognitive state is assigned between participants; all five acoustic characteristics are tested within each participant. The pre-test and pending items in `TODO.md` are unchanged.

## Design and treatments

Choose a separate session cohort in this order:

| Order | State | Demo session | Collection session |
|---|---|---|---|
| 1 | Focus | `mapping_demo` | `mapping_focus` |
| 2 | Effort | `mapping_demo_effort` | `mapping_effort` |
| 3 | Relaxation | `mapping_demo_relaxation` | `mapping_relaxation` |
| 4 | Mental fatigue | `mapping_demo_mental_fatigue` | `mapping_mental_fatigue` |
| 5 | Drowsiness | `mapping_demo_drowsiness` | `mapping_drowsiness` |

Everyone in a selected session receives that one state throughout. The software does not automatically open the next cohort or stop based on results. This list is the researcher-facing cohort order, not a within-person state sequence. Stress is not included in this revision.

Participants complete five randomly ordered acoustic blocks: pitch, brightness, roughness, noisiness and pulsation rate. Each characteristic has **five levels total**: two below the shared reference, the reference at index 2, and two above. The reference is assigned 100 and is not entered as a response. The four comparison levels are randomized, with outermost levels excluded from the first position.

**Five blocks × four estimates = 20 numerical estimates per participant.** Separate spoken attention checks follow blocks 2 and 4 (rounds 9 and 18), giving 22 oTree rounds. Reference and comparison audio remain replayable. The schedule and treatment metadata are snapshotted at session creation; reloads do not reassign or reshuffle them. Definitions live in `design.py`. Practice uses the selected state. Judgments concern represented quantities, not actual or induced mental states.

## Run without PowerShell activation

From `main-study`:

```powershell
$env:PATH = "$PWD\.venv\Scripts;$env:PATH"
.\.venv\Scripts\otree.exe devserver 8001
```

Open http://localhost:8001 and choose a **DEMO audio** cohort. The PATH line is needed because oTree launches another process named `otree`. In another PowerShell window in `main-study`:

```powershell
.\.venv\Scripts\python.exe dashboard.py
```

Open http://127.0.0.1:8765. Use **Load mock example** or select an oTree CSV. The dashboard is loopback-only, uses no external services/CDNs, and analyzes uploaded CSV contents in local process memory. `.ps1` convenience launchers exist, but direct commands work when PowerShell blocks scripts; no policy change is necessary.

For a fresh installation, create `.venv` with Python 3.11+ and install `requirements.txt`. `requirements-lock.txt` records the verified environment. `prepare_demo.py` generates demo audio using Windows speech for the separate checks. `--force` replaces draft demo assets only; approved manifests are never overwritten. Speech pronunciation remains an open to-do.

## Demo stimulus migration

The five-level manifest reuses existing ten-level demo audio at indices **0, 2, 4, 6, 8**. Old index 4 is now reference index 2. This gives symmetric physical ratios around the reference; old high endpoint 9 is not used. Existing audio bytes and spoken checks were left intact. The previous manifest is archived at `outputs/legacy-ten-level/stimuli.json`.

Fresh demo generation now also uses five levels with exponents −4, −2, 0, 2, 4 of the original per-axis multipliers. Fresh asset names differ from reused ones; the manifest is authoritative. All axes share one reference file. Demo WAVs are 8-second mono PCM-16 at 24 kHz, with fades and equal digital RMS before fades. They are not perceptually validated or loudness matched. Final ranges/spacing remain dependent on the pre-test.

Physical X scales are positive: fundamental Hz; adjacent harmonic amplitude ratio for brightness; 70-Hz AM depth for roughness; added noise/tonal RMS ratio for noisiness; slow-AM Hz at fixed depth for pulsation. Controls are not validated perceptual scales. Changing X parameterization changes the meaning of a scaling exponent.

## Mock data and daily analysis

```powershell
# Balanced simulations covering all five states:
.\.venv\Scripts\python.exe mock_data.py --participants 120 --seed 42
# A single state cohort:
.\.venv\Scripts\python.exe mock_data.py --state focus --participants 30 --output outputs/mock-focus.csv
.\.venv\Scripts\python.exe analysis.py outputs/mock-trials.csv --output outputs/mock-analysis
```

Options include `--noise`, `--failure-rate`, `--dropout-rate`, `--seed`, `--participants` and `--output`. Simulations include opposite polarities, unstructured responders, check failures and unfinished trials. These are software fixtures, not empirical predictions. Mock rows are permanently marked, and no collection database is populated or modified.

Use oTree **Data → mapping custom export** for trial-level data. Standard app-long and combined-wide exports also work. Records contain state/treatment order, design version, exact physical values, filenames, reference metadata, responses, playback starts, page durations, check/completion outcomes and profile fields. Other questionnaire details are in onboarding/debrief exports. Empty, unassigned rows left by failed session creation are omitted from the custom export. Assigned unfinished trials remain included.

The dashboard displays treatment counts and orders mappings by focus, effort, relaxation, mental fatigue, drowsiness. Upload the latest cumulative CSV for daily inspection. Different states sharing one manifest/design can be analyzed together, remaining separate mappings. Different manifests, real/demo/mock types, mixed states within one participant, and older-design exports are rejected. Identical duplicate records are removed; conflicting duplicates are rejected. Keep original exports immutable and preserve session/participant IDs when combining files.

**Restart the server and create new sessions after this revision.** Do not continue old 29-round development sessions. Their database rows and old outputs are retained; no data is reset or converted. Keep older-design CSVs separate from current exports. For sequential recruitment, document collection conditions and predefine sample/stopping decisions.

## Analysis

1. Require both attention checks passed and four complete, positive, finite, distinct-level responses per mapping. Partial participants may contribute complete blocks only once both checks are passed. Exclusions retain explicit reasons. No outlier trimming or winsorization is applied.
2. Fit free-intercept OLS: `ln(Y/100) = intercept + m × ln(X/Xref)`, converted to `Y = b × X^m`. Preserve individual slopes, r, p, b and predicted Y at reference. Constant responses receive r=0 and no significant polarity.
3. Exclude the assigned reference by default. `--include-reference` / the dashboard checkbox adds it once for a labeled sensitivity analysis, rather than calling it an observed response.
4. Compute the two-sided alpha=.05 Pearson threshold from actual n. With four responses, **|r| > .95** is required. This is a demanding exploratory classifier: nonsignificance does not demonstrate absence of meaningful interpretation. All eligible slopes remain visible, including nonsignificant ones.
5. Calculate geometric means and group fits separately for significant positive/negative groups. Report polarity proportion, unanimity among all eligible/polarized participants, both group fits, and majority-group |r|. Broad effectiveness requires PP>.60, U(pol)>.70 and majority |r|>.80; conditional omits PP. Ties have no majority fit. These retained scores are secondary exploratory outputs, not validated decision rules. Fits following polarity selection can look strong by construction.

The CLI saves JSON, individual/group fits, mapping summaries and exclusions. The dashboard downloads JSON and summary CSV. No hierarchical model, confidence intervals or multiplicity correction was added. `--ignore-attention` is a labeled sensitivity analysis. Playback counts track starts/resumes, not proof of listening. Response time covers the response page, excluding the block introduction. Listening duration remains pending in `TODO.md`.

## Collection readiness

Collection sessions refuse draft manifests. After the pre-test, supply five levels per axis from the selected base, preserving one common reference, and update manifest version/status, units/definitions, values, IDs, filenames and SHA-256 checksums. Validation checks shape, positive ordering, IDs, safe paths, reference consistency and checksums; it cannot establish audibility, duration, calibrated loudness or perceptual independence. Never replace assets used by existing sessions. Archive source, audio, manifests and dependencies with data.

GDPR wording, the initial listening comprehension check, English speech correction and listening-duration tracking remain pending in `TODO.md`. Finalize consent/privacy/contact/retention information, compensation and withdrawal procedures before recruitment. No online deployment or Prolific payment/completion integration has been performed. Use supported oTree hosting with `OTREE_ADMIN_PASSWORD`, `OTREE_SECRET_KEY`, `OTREE_AUTH_LEVEL=STUDY` and `OTREE_PRODUCTION=1`; deploy approved audio and manually test target browsers and reconnects.

## Verification

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe tests/run_bots.py
.\.venv\Scripts\python.exe -m pip check
```

`tests/run_bots.py` automatically exercises all five cohorts in isolated temporary workspaces and checks that custom/app/wide exports give identical fits, without resetting the collection database. Automated tests cover treatment order, one-state assignment, complete acoustic/level coverage, check positions, known exponents, actual-n thresholds, simulations, invalid mixed-state/legacy records, duplicate handling, production gating and wide CSV import. Bots validate forms, templates and exports, not audio perception. A normal oTree custom export may also include older sessions from its database; keep those separate for analysis.

## Methodological basis

The supplied research brief provides the original template: Walker (2002), DOI 10.1037/1076-898X.8.4.211; Axon, Goldsmith & Creese (2018), DOI 10.17743/jaes.2018.0057. Five levels and separate state cohorts are subsequent project decisions, not exact replication claims. Official oTree documentation: https://otree.readthedocs.io/en/latest/admin.html and https://otree.readthedocs.io/en/latest/treatments.html.
