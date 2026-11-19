"""Shared experimental contract for collection, simulation and analysis."""
import hashlib
import json
import math
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIMENSIONS = {
    'focus': ('Focus', 'The degree of concentration on the current work task. Higher values mean more focused attention; lower values mean less focused attention.'),
    'effort': ('Effort', 'The amount of mental effort invested in the current work task. Higher values mean greater mental effort; lower values mean less mental effort.'),
    'relaxation': ('Relaxation', 'The degree of mental relaxation or calmness during work. Higher values mean more relaxed or calm; lower values mean less relaxed or calm.'),
    'mental_fatigue': ('Mental fatigue', 'The degree of mental tiredness or exhaustion associated with work. Higher values mean more mentally fatigued; lower values mean less mentally fatigued.'),
    'drowsiness': ('Drowsiness', 'The degree of sleepiness or difficulty staying awake. Higher values mean more drowsy; lower values mean less drowsy.'),
}
ACOUSTICS = ['pitch', 'brightness', 'roughness', 'noisiness', 'pulse_frequency']
DESIGN_VERSION = 'between-state-five-level-v1'
REFERENCE_INDEX = 2
N_LEVELS = 5
N_ESTIMATES = N_LEVELS - 1
N_BLOCKS = len(ACOUSTICS)
ATTENTION_AFTER_BLOCKS = (2, 4)
N_ROUNDS = N_BLOCKS * (N_LEVELS - 1) + 2


def load_manifest(path=None, require_audio=True, production=False):
    manifest = json.loads(Path(path or ROOT / 'stimuli.json').read_text(encoding='utf-8'))
    if production and manifest.get('status') != 'approved':
        raise ValueError('Collection blocked: stimuli.json must have status approved after stimulus pre-test and listening QA.')
    if not manifest.get('base_id') or not manifest.get('version'):
        raise ValueError('A single base_id and manifest version are required.')
    for name in ACOUSTICS:
        axis = manifest['axes'][name]
        levels = axis['levels']
        if len(levels) != N_LEVELS or axis['reference_index'] != REFERENCE_INDEX:
            raise ValueError('Each axis needs five levels and reference_index=2.')
        values = [float(s['physical_value']) for s in levels]
        if any(not math.isfinite(x) or x <= 0 for x in values) or any(a >= b for a, b in zip(values, values[1:])):
            raise ValueError(f'{name}: physical values must be finite, positive and increasing.')
        if not axis.get('unit') or not axis.get('parameter_definition'):
            raise ValueError(f'{name}: unit and physical parameter definition are required.')
        if len({s['stimulus_id'] for s in levels}) != N_LEVELS:
            raise ValueError('Stimulus IDs must be unique within an axis.')
    references = [manifest['axes'][a]['levels'][REFERENCE_INDEX]['audio'] for a in ACOUSTICS]
    if len(set(references)) != 1:
        raise ValueError('All axes must use the same base reference audio.')
    assets = [s for a in manifest['axes'].values() for s in a['levels']] + manifest['attention_checks']
    if len(manifest['attention_checks']) != 2:
        raise ValueError('Exactly two separate spoken attention checks are required.')
    for asset in assets:
        path = (ROOT / '_static' / asset['audio']).resolve()
        if not path.is_relative_to((ROOT / '_static').resolve()):
            raise ValueError('Audio path escapes _static.')
        if require_audio:
            if not path.is_file() or not path.stat().st_size:
                raise ValueError(f'Missing audio: {path}. Run python prepare_demo.py for demo assets.')
            if hashlib.sha256(path.read_bytes()).hexdigest() != asset.get('sha256'):
                raise ValueError(f'Audio checksum mismatch: {path}')
    return manifest


def digest(manifest):
    return hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()


def schedule(manifest, participant_index, rng=None, cognitive_state='focus'):
    rng = rng or random.SystemRandom()
    if cognitive_state not in DIMENSIONS:
        raise ValueError(f'Unknown cognitive state: {cognitive_state!r}')
    # One fixed state per cohort/participant; all acoustics within participant.
    # State list order is the cohort order, never a within-person sequence.
    blocks = list(ACOUSTICS)
    rng.shuffle(blocks)
    trials = []
    for block, acoustic in enumerate(blocks, 1):
        dimension = cognitive_state
        axis = manifest['axes'][acoustic]
        levels = [i for i in range(N_LEVELS) if i != REFERENCE_INDEX]
        rng.shuffle(levels)
        if levels[0] in (0, N_LEVELS - 1):
            swap = next(i for i, value in enumerate(levels) if value not in (0, N_LEVELS - 1))
            levels[0], levels[swap] = levels[swap], levels[0]
        ref = axis['levels'][REFERENCE_INDEX]
        for position, level in enumerate(levels, 1):
            stimulus = axis['levels'][level]
            trials.append(dict(kind='estimate', block_order=block, sequence_position=position,
                dimension=dimension, acoustic=acoustic, mapping_id=f'{dimension}__{acoustic}',
                stimulus_id=stimulus['stimulus_id'], audio=stimulus['audio'],
                physical_value=stimulus['physical_value'], unit=axis['unit'],
                parameter_definition=axis['parameter_definition'], level_index=level,
                reference_id=ref['stimulus_id'], reference_audio=ref['audio'],
                reference_x=ref['physical_value'], reference_value=100))
        if block in ATTENTION_AFTER_BLOCKS:
            check = manifest['attention_checks'][ATTENTION_AFTER_BLOCKS.index(block)]
            trials.append(dict(kind='attention', block_order=block, sequence_position=N_LEVELS,
                               dimension=dimension, audio=check['audio'], expected=check['answer'], mapping_id='attention'))
    for i, trial in enumerate(trials, 1):
        trial['trial_index'] = i
        trial.update(design_version=DESIGN_VERSION, cognitive_state=cognitive_state,
                     treatment_order=list(DIMENSIONS).index(cognitive_state) + 1,
                     n_levels=N_LEVELS, n_estimates=N_ESTIMATES)
    return trials


EXPORT_FIELDS = ['trial_index', 'kind', 'block_order', 'sequence_position', 'mapping_id',
    'design_version', 'cognitive_state', 'treatment_order', 'n_levels', 'n_estimates',
    'dimension', 'acoustic', 'base_id', 'stimulus_id', 'audio', 'physical_value', 'unit',
    'parameter_definition', 'level_index', 'reference_id', 'reference_audio', 'reference_x',
    'reference_value', 'magnitude_estimate', 'attention_pass', 'trial_completed',
    'reference_plays', 'stimulus_plays', 'response_ms', 'manifest_version', 'manifest_hash',
    'is_mock', 'is_demo']
PROFILE_FIELDS = ['age', 'gender', 'musical_years', 'listening_device', 'browser_info']
CSV_FIELDS = ['session_code', 'participant_code', 'participant_label'] + EXPORT_FIELDS + PROFILE_FIELDS
