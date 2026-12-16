"""Shared experimental contract for collection, simulation and analysis."""
import hashlib
import json
import math
import random
import re
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROLIFIC_ID_PATTERN = re.compile(r'[A-Za-z0-9]{24}')
DIMENSIONS = {
    'focus': ('Focus', "Focus refers to the extent to which a person's attention is directed toward their current activity. High focus means that a person is concentrating on the activity rather than attending to unrelated thoughts or stimuli."),
    'workload': ('Mental Workload', "Mental workload refers to the extent to which a person's mental resources are occupied by their current activity. High mental workload means that the activity places considerable demands on their cognitive resources."),
    'mental_fatigue': ('Mental Fatigue', 'Mental fatigue is the feeling of mental tiredness that can build up after sustained mental effort. Higher values mean greater mental fatigue.'),
    'relaxation': ('Relaxation', 'Relaxation refers to the extent to which a person feels mentally calm and at ease. High relaxation means that a person experiences little mental tension or agitation.'),
    'stress': ('Stress', 'Stress is the feeling that the demands of your work strain your ability to cope. Higher values indicate greater stress.'),
    'drowsiness': ('Drowsiness', 'Drowsiness means feeling sleepy and having difficulty staying awake.'),
}
ACOUSTICS = ['pitch', 'brightness', 'roughness', 'noisiness', 'pulse_frequency']
STATE_PAIRS = tuple(combinations(DIMENSIONS, 2))
INITIAL_STATE_PAIR = ('focus', 'stress')
DESIGN_VERSION = 'paired-state-endpoints-v2'
REFERENCE_INDEX = 2
N_LEVELS = 5
N_ESTIMATES = 2
N_PRESENTED_LEVELS = 3
ENDPOINTS = (0, 2)
N_BLOCKS = 2 * len(ACOUSTICS)
ATTENTION_AFTER_BLOCKS = (4, 8)
N_COMPARISONS = N_BLOCKS * N_ESTIMATES + 2
N_ROUNDS = N_COMPARISONS + 3  # Two comparison checks and one spoken check in the current protocol.


def state_key(key):
    return 'workload' if key == 'effort' else key


def canonical_pair(states):
    if not isinstance(states, (list, tuple)) or len(states) != 2:
        raise ValueError('Choose exactly two different cognitive states.')
    keys = tuple(map(state_key, states))
    for pair in STATE_PAIRS:
        if pair == keys or pair[::-1] == keys:
            return pair
    raise ValueError(f'Invalid cognitive-state pair: {states!r}')


def balanced_pairs(value):
    try:
        pairs = tuple(canonical_pair([key.strip() for key in item.split('+')]) for item in value.split(','))
        if len(pairs) in (1, 3) and len(set(pairs)) == len(pairs):
            return pairs
    except ValueError:
        pass
    raise ValueError('Enter one pair or three distinct comma-separated pairs in balanced_state_pairs. '
                     'Use + between the two state keys in each pair.')


def load_manifest(path=None, require_audio=True, production=False):
    manifest = json.loads(Path(path or ROOT / 'stimuli.json').read_text(encoding='utf-8'))
    if production and manifest.get('status') != 'approved':
        raise ValueError('Collection blocked: stimuli.json must have status approved after stimulus pre-test and listening QA.')
    if not manifest.get('base_id') or not manifest.get('version'):
        raise ValueError('A single base_id and manifest version are required.')
    for name in ACOUSTICS:
        axis = manifest['axes'][name]
        levels = axis['levels']
        if len(levels) not in (N_PRESENTED_LEVELS, N_LEVELS) or axis['reference_index'] != len(levels) // 2:
            raise ValueError('Each axis needs three or five ordered levels with the shared reference in the middle.')
        values = [float(s['physical_value']) for s in levels]
        if any(not math.isfinite(x) or x < 0 for x in values) or any(a >= b for a, b in zip(values, values[1:])):
            raise ValueError(f'{name}: physical values must be finite, nonnegative and increasing.')
        if not axis.get('unit') or not axis.get('parameter_definition'):
            raise ValueError(f'{name}: unit and physical parameter definition are required.')
        if len({s['stimulus_id'] for s in levels}) != len(levels):
            raise ValueError('Stimulus IDs must be unique within an axis.')
    axes = [manifest['axes'][a] for a in ACOUSTICS]
    references = [axis['levels'][axis['reference_index']]['audio'] for axis in axes]
    if len(set(references)) != 1:
        raise ValueError('All axes must use the same base reference audio.')
    assets = [axis['levels'][i] for axis in axes for i in (0, axis['reference_index'], -1)] + manifest['attention_checks']
    if len(manifest['attention_checks']) not in (1, 2):
        raise ValueError('A manifest needs one spoken check, or two for the earlier protocol.')
    if 'comparison_attention_target' in manifest and (
            manifest['comparison_attention_target'] != 500 or len(manifest['attention_checks']) != 1):
        raise ValueError('Comparison attention checks require a target of 500 and one spoken check.')
    questionnaire_target = manifest.get('questionnaire_attention_target', 4)
    if type(questionnaire_target) is not int or questionnaire_target not in range(1, 8):
        raise ValueError('The questionnaire attention target must be an integer from 1 to 7.')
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


def comparison_count(manifest):
    return N_COMPARISONS + (2 if 'comparison_attention_target' in manifest else 0)


def schedule(manifest, participant_index, rng=None, cognitive_states=INITIAL_STATE_PAIR):
    rng = rng or random.SystemRandom()
    pair = canonical_pair(cognitive_states)
    presented = pair[::-1] if participant_index % 2 else pair
    blocks = []
    for state_order, state in enumerate(presented, 1):
        acoustics = list(ACOUSTICS)
        rng.shuffle(acoustics)
        blocks.extend((state_order, state, acoustic) for acoustic in acoustics)
    repeat_after = {rng.randint(2, 4), len(ACOUSTICS) + rng.randint(2, 4)}
    spoken_checks = dict(zip(ATTENTION_AFTER_BLOCKS, manifest['attention_checks']))
    use_questionnaire_checks = len(spoken_checks) == 1
    questionnaire_target = manifest.get('questionnaire_attention_target', 4)
    comparison_target = manifest.get('comparison_attention_target')
    trials = []
    for block, (state_order, dimension, acoustic) in enumerate(blocks, 1):
        axis = manifest['axes'][acoustic]
        levels = list(ENDPOINTS)
        rng.shuffle(levels)
        ref = axis['levels'][axis['reference_index']]
        for position, level in enumerate(levels, 1):
            stimulus = axis['levels'][0 if level == 0 else -1]
            trials.append(dict(kind='estimate', block_order=block, sequence_position=position, state_order=state_order,
                dimension=dimension, acoustic=acoustic, mapping_id=f'{dimension}__{acoustic}',
                stimulus_id=stimulus['stimulus_id'], audio=stimulus['audio'],
                physical_value=stimulus['physical_value'], unit=axis['unit'],
                parameter_definition=axis['parameter_definition'], level_index=level,
                reference_id=ref['stimulus_id'], reference_audio=ref['audio'],
                reference_x=ref['physical_value'], reference_value=100))
        if manifest.get('repeat_condition') == 'pitch_low' and block % len(ACOUSTICS) == 0:
            original = next(t for t in trials if t['kind'] == 'estimate' and
                            t['state_order'] == state_order and t['acoustic'] == 'pitch' and t['level_index'] == 0)
            trials.append(dict(original, kind='repeat', block_order=block, sequence_position=N_ESTIMATES + 1,
                               repeat_of_trial_index=trials.index(original) + 1))
        elif not manifest.get('repeat_condition') and block in repeat_after:
            trials.append(dict(kind='reference_check', block_order=block, sequence_position=N_ESTIMATES + 1,
                               state_order=state_order, dimension=dimension,
                               mapping_id=f'{dimension}__reference_check', stimulus_id=ref['stimulus_id'],
                               audio=ref['audio'], physical_value=ref['physical_value'], level_index=1,
                               reference_id=ref['stimulus_id'], reference_audio=ref['audio'],
                               reference_x=ref['physical_value'], reference_value=100, expected=100))
        if block in spoken_checks:
            check = spoken_checks[block]
            trials.append(dict(kind='attention', block_order=block, sequence_position=N_PRESENTED_LEVELS, state_order=state_order,
                               dimension=dimension, audio=check['audio'], expected=check['answer'], mapping_id='attention'))
        if comparison_target is not None and block % len(ACOUSTICS) == 3:
            trials.append(dict(kind='comparison_attention', block_order=block,
                               sequence_position=trials[-1]['sequence_position'] + 1,
                               state_order=state_order, dimension=dimension, mapping_id='comparison_attention',
                               stimulus_id=ref['stimulus_id'], reference_id=ref['stimulus_id'],
                               audio=ref['audio'], reference_audio=ref['audio'], reference_value=100,
                               comparison_attention_expected=comparison_target))
        if use_questionnaire_checks and block % len(ACOUSTICS) == 0:
            trials[-1]['questionnaire_attention_expected'] = questionnaire_target
    comparison_number = 0
    for i, trial in enumerate(trials, 1):
        trial['trial_index'] = i
        if trial['kind'] != 'attention':
            comparison_number += 1
            trial['comparison_number'] = comparison_number
        trial.update(design_version=DESIGN_VERSION, cognitive_state=trial['dimension'], state_pair='__'.join(pair),
                     treatment_order=STATE_PAIRS.index(pair) + 1,
                     n_levels=N_PRESENTED_LEVELS, n_estimates=N_ESTIMATES)
    return trials


STATE_DIFFERENTIALS = (
    ('bodily_salience', 'How strongly do you feel it in your body?', 'Not at all', 'Extremely strongly'),
    ('mental_salience', 'How strongly do you feel it in your mind?', 'Not at all', 'Extremely strongly'),
    ('valence', 'How pleasant does it feel?', 'Extremely unpleasant', 'Extremely pleasant'),
    ('controllability', 'How much can you control it?', 'Not at all', 'Completely'),
    ('arousal', 'How wide awake, alert, or activated do you feel when experiencing it?',
     'Extreme sleepiness', 'Extremely high arousal'),
    ('desired_intensity', 'How much would you ideally like to experience it on average?',
     'Not at all', 'An extreme amount'),
    ('usefulness', 'How useful is experiencing it to you?', 'Not at all useful', 'Extremely useful'),
)
STATE_RATING_FIELDS = ['state_clarity', *(row[0] for row in STATE_DIFFERENTIALS)]
STATE_FEEDBACK_FIELDS = [*STATE_RATING_FIELDS, 'questionnaire_attention_answer',
                         'state_sound_description', 'state_valence', 'state_activation',
                         'state_desirability', 'state_usefulness', 'state_controllability']

EXPORT_FIELDS = ['trial_index', 'kind', 'block_order', 'sequence_position', 'comparison_number', 'mapping_id',
    'design_version', 'cognitive_state', 'state_pair', 'state_order', 'treatment_order', 'n_levels', 'n_estimates',
    'dimension', 'acoustic', 'base_id', 'stimulus_id', 'audio', 'physical_value', 'unit',
    'parameter_definition', 'level_index', 'reference_id', 'reference_audio', 'reference_x',
    'reference_value', 'magnitude_estimate', 'attention_pass', 'trial_completed', 'repeat_of_trial_index',
    'reference_plays', 'stimulus_plays', 'reference_listen_time_s', 'comparison_listen_time_s',
    'response_ms', *STATE_FEEDBACK_FIELDS, 'questionnaire_attention_expected', 'comparison_attention_expected',
    'manifest_version', 'manifest_hash',
    'is_mock', 'is_demo']
PROFILE_FIELDS = ['age', 'gender', 'musical_years', 'listening_device', 'browser_info',
                  'browser_audio_output', 'headphone_screen_answers', 'headphone_screen_correct_answers',
                  'headphone_screen_score', 'headphone_screen_trial_count',
                  'huggins_pitch_answer', 'huggins_pitch_target', 'huggins_pitch_correct', 'prolific_id']
CSV_FIELDS = ['session_code', 'participant_code', 'participant_label'] + EXPORT_FIELDS + PROFILE_FIELDS
