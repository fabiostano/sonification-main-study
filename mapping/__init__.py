import json
import math
import random
import hashlib
from collections import Counter
from urllib.parse import urlencode
from os import environ
from otree.api import *
from otree.database import db
from sqlalchemy import func
from onboarding import eligible
from design import N_ROUNDS, DIMENSIONS, CSV_FIELDS, canonical_pair, comparison_count, load_manifest, digest, schedule
from design import STATE_DIFFERENTIALS, STATE_FEEDBACK_FIELDS, STATE_RATING_FIELDS, balanced_pairs, state_key


class C(BaseConstants):
    NAME_IN_URL = 'mapping'
    PLAYERS_PER_GROUP = None
    NUM_ROUNDS = N_ROUNDS


class Subsession(BaseSubsession):
    pass


class Group(BaseGroup):
    pass


def state_rating():
    return models.IntegerField(choices=list(range(1, 8)), widget=widgets.RadioSelectHorizontal)


class Player(BasePlayer):
    trial_json = models.LongStringField()
    magnitude_estimate = models.FloatField(label='Your estimate')
    attention_answer = models.StringField(label='Enter the word requested in the audio')
    attention_pass = models.BooleanField()
    trial_completed = models.BooleanField(initial=False)
    reference_plays = models.IntegerField(initial=0, min=0)
    stimulus_plays = models.IntegerField(initial=0, min=0)
    response_ms = models.FloatField(initial=0, min=0)
    reference_listen_time_s = models.FloatField(blank=True, min=0)
    comparison_listen_time_s = models.FloatField(blank=True, min=0)
    state_clarity = state_rating()
    bodily_salience = state_rating()
    mental_salience = state_rating()
    valence = state_rating()
    controllability = state_rating()
    arousal = state_rating()
    desired_intensity = state_rating()
    usefulness = state_rating()
    questionnaire_attention_answer = state_rating()
    state_sound_description = models.LongStringField(blank=True)  # Retained for earlier sessions and exports.
    state_valence = state_rating()
    state_activation = state_rating()
    state_desirability = state_rating()
    state_usefulness = state_rating()
    state_controllability = state_rating()


def magnitude_estimate_error_message(player, value):
    if not math.isfinite(value) or value <= 0:
        return 'Enter any positive finite number. Decimals and 100 are allowed; there is no upper limit.'


def response_ms_error_message(player, value):
    if not math.isfinite(value) or value < 0:
        return 'Invalid response duration.'


def creating_session(subsession):
    session = subsession.session
    balanced = session.config.get('balanced', False)
    if subsession.round_number == 1:
        demo = session.config.get('demo', False)
        manifest = load_manifest(path=environ.get('MAPPING_DEMO_MANIFEST') if demo else None,
                                 production=not demo)
        session.manifest = manifest
        session.manifest_hash = digest(manifest)
        if balanced:
            balanced_pairs(session.config['balanced_state_pairs'])
        else:
            pair = canonical_pair(session.config.get('cognitive_states'))
            offset = random.SystemRandom().randrange(2)
        for p in subsession.get_players():
            p.participant.profile = {}
            p.participant.schedule = [] if balanced else make_schedule(session, pair, p.participant.id_in_session - 1 + offset)
    if not balanced:
        for p in subsession.get_players():
            if subsession.round_number <= len(p.participant.schedule):
                p.trial_json = json.dumps(p.participant.schedule[subsession.round_number - 1])


def make_schedule(session, pair, order_index):
    manifest = session.manifest
    trials = schedule(manifest, order_index, cognitive_states=pair)
    for t in trials:
        t.update(base_id=manifest['base_id'], manifest_version=manifest['version'],
                 manifest_hash=session.manifest_hash, is_mock=False,
                 is_demo=session.config.get('demo', False))
    return trials


def assign_balanced_order(player):
    session, participant = player.session, player.participant
    if not session.config.get('balanced'):
        return
    if db._db.get_bind().dialect.name == 'postgresql':
        key = int.from_bytes(hashlib.sha256(session.code.encode()).digest()[:8], 'big', signed=True)
        with db._db.no_autoflush:
            db.query(func.pg_advisory_xact_lock(key)).scalar()
        db._db.refresh(participant, ['_vars'])
    if participant.vars.get('assigned_state_order'):
        return
    assigned = Counter(tuple(person.vars.get('assigned_state_order') or ()) for person in session.get_participants())
    options = [order for pair in balanced_pairs(session.config['balanced_state_pairs']) for order in (pair, pair[::-1])]
    minimum = min(assigned[order] for order in options)
    order = random.SystemRandom().choice([order for order in options if assigned[order] == minimum])
    pair = canonical_pair(order)
    trials = make_schedule(session, pair, int(order != pair))
    participant.schedule = trials
    for mapping_player in Player.objects_filter(participant=participant).all():
        if mapping_player.round_number <= len(trials):
            mapping_player.trial_json = json.dumps(trials[mapping_player.round_number - 1])
    participant.assigned_state_order = list(order)


def vars_for_admin_report(subsession):
    session = subsession.session
    wide_export_url = '/ExportWide?' + urlencode(dict(session_code=session.code, format='csv_bom'))
    if not session.config.get('balanced'):
        return dict(allocation_rows=[], wide_export_url=wide_export_url)
    people = session.get_participants()
    starts = Counter(tuple(person.vars.get('assigned_state_order') or ()) for person in people)
    finishes = Counter(tuple(person.vars.get('assigned_state_order') or ()) for person in people
                       if person.vars.get('finished'))
    return dict(wide_export_url=wide_export_url, allocation_rows=[
        dict(order=' → '.join(DIMENSIONS[key][0] for key in order),
             assigned=starts[order], completed=finishes[order])
        for pair in balanced_pairs(session.config['balanced_state_pairs']) for order in (pair, pair[::-1])
    ])


def trial(player):
    return json.loads(player.field_maybe_none('trial_json') or '{}')


def context(player):
    t = trial(player)
    label = DIMENSIONS[state_key(t['dimension'])][0]
    return dict(t=t, label=label, tutorial=False,
                progress=round(100*(player.round_number-1)/len(player.participant.schedule)),
                audio_a=t.get('reference_audio'), audio_b=t['audio'],
                playback_key=f'{player.participant.code}-{player.round_number}',
                playback_instruction='Play both sounds before entering your estimate.',
                comparison_attention=t['kind'] == 'comparison_attention',
                n_comparisons=comparison_count(player.session.manifest))


class Estimate(Page):
    form_model = 'player'
    form_fields = ['magnitude_estimate', 'reference_plays', 'stimulus_plays', 'response_ms',
                   'reference_listen_time_s', 'comparison_listen_time_s']
    vars_for_template = staticmethod(context)

    @staticmethod
    def is_displayed(player):
        return eligible(player) and trial(player).get('kind') in (
            'estimate', 'reference_check', 'repeat', 'comparison_attention')

    @staticmethod
    def error_message(player, values):
        if not values['reference_plays'] or not values['stimulus_plays']:
            return 'Play both sounds before entering your estimate.'

    @staticmethod
    def before_next_page(player, timeout_happened):
        t = trial(player)
        if t['kind'] == 'reference_check':
            player.attention_pass = player.magnitude_estimate == t['expected']
        elif t['kind'] == 'comparison_attention':
            player.attention_pass = player.magnitude_estimate == t['comparison_attention_expected']
        player.trial_completed = True


class Attention(Page):
    form_model = 'player'
    form_fields = ['attention_answer', 'reference_plays', 'stimulus_plays', 'response_ms']
    vars_for_template = staticmethod(context)

    @staticmethod
    def is_displayed(player):
        return eligible(player) and trial(player).get('kind') == 'attention'

    @staticmethod
    def before_next_page(player, timeout_happened):
        player.attention_pass = player.attention_answer.strip().casefold() == trial(player)['expected'].casefold()
        player.trial_completed = True


class StateFeedback(Page):
    form_model = 'player'

    @staticmethod
    def get_form_fields(player):
        if trial(player).get('questionnaire_attention_expected') is not None:
            return [*STATE_RATING_FIELDS, 'questionnaire_attention_answer']
        return STATE_RATING_FIELDS

    @staticmethod
    def is_displayed(player):
        if not eligible(player):
            return False
        schedule = player.participant.schedule
        if player.round_number > len(schedule):
            return False
        return (player.round_number == len(schedule) or
                trial(player)['state_order'] != schedule[player.round_number]['state_order'])

    @staticmethod
    def vars_for_template(player):
        return dict(state_label=DIMENSIONS[state_key(trial(player)['dimension'])][0],
                    questionnaire_attention_expected=trial(player).get('questionnaire_attention_expected'),
                    differentials=[dict(field=field, label=label, low=low, high=high)
                                   for field, label, low, high in STATE_DIFFERENTIALS])

    @staticmethod
    def before_next_page(player, timeout_happened):
        if player.round_number == len(player.participant.schedule):
            player.participant.finished = True


class StateTransition(Page):
    @staticmethod
    def is_displayed(player):
        return StateFeedback.is_displayed(player) and player.round_number < len(player.participant.schedule)

    @staticmethod
    def vars_for_template(player):
        next_trial = player.participant.schedule[player.round_number]
        label, definition = DIMENSIONS[state_key(next_trial['dimension'])]
        return dict(state_label=label, definition=definition)


def custom_export(players):
    yield CSV_FIELDS
    for p in players:
        snapshot = p.field_maybe_none('trial_json')
        if not snapshot:
            # Abandoned session creation can leave unassigned database rows.
            continue
        t = json.loads(snapshot)
        t.pop('expected', None)
        manifest = p.session.manifest or {}
        t.update(session_code=p.session.code, participant_code=p.participant.code, participant_label=p.participant.label,
            prolific_id=p.participant.vars.get('prolific_id', ''),
            base_id=manifest.get('base_id', ''), manifest_version=manifest.get('version', ''),
            manifest_hash=p.session.manifest_hash, is_mock=False, is_demo=p.session.config.get('demo', False))
        for key in ['magnitude_estimate', 'attention_pass', 'trial_completed', 'reference_plays', 'stimulus_plays',
                    'reference_listen_time_s', 'comparison_listen_time_s', 'response_ms',
                    *STATE_FEEDBACK_FIELDS]:
            t[key] = p.field_maybe_none(key)
        t.update(p.participant.profile or {})
        yield [t.get(key, '') for key in CSV_FIELDS]


page_sequence = [Estimate, Attention, StateFeedback, StateTransition]
