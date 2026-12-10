import json
import math
import random
from os import environ
from otree.api import *
from onboarding import eligible
from design import N_ROUNDS, N_COMPARISONS, DIMENSIONS, CSV_FIELDS, canonical_pair, load_manifest, digest, schedule
from design import STATE_DIFFERENTIALS, STATE_FEEDBACK_FIELDS, state_key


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
    state_sound_description = models.LongStringField(blank=True)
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
    if subsession.round_number == 1:
        demo = session.config.get('demo', False)
        manifest = load_manifest(path=environ.get('MAPPING_DEMO_MANIFEST') if demo else None,
                                 production=not demo)
        pair = canonical_pair(session.config.get('cognitive_states'))
        offset = random.SystemRandom().randrange(2)
        session.manifest = manifest
        session.manifest_hash = digest(manifest)
        for p in subsession.get_players():
            p.participant.schedule = schedule(manifest, p.participant.id_in_session - 1 + offset, cognitive_states=pair)
            for t in p.participant.schedule:
                t.update(base_id=manifest['base_id'], manifest_version=manifest['version'],
                         manifest_hash=session.manifest_hash, is_mock=False,
                         is_demo=session.config.get('demo', False))
            p.participant.profile = {}
    for p in subsession.get_players():
        p.trial_json = json.dumps(p.participant.schedule[subsession.round_number - 1])


def trial(player):
    return json.loads(player.trial_json)


def context(player):
    t = trial(player)
    label = DIMENSIONS[state_key(t['dimension'])][0]
    return dict(t=t, label=label, tutorial=False, progress=round(100*(player.round_number-1)/N_ROUNDS),
                audio_a=t.get('reference_audio'), audio_b=t['audio'],
                playback_key=f'{player.participant.code}-{player.round_number}',
                playback_instruction='Play both sounds before entering your estimate.',
                demo=player.session.config.get('demo', False), n_comparisons=N_COMPARISONS)


class Estimate(Page):
    form_model = 'player'
    form_fields = ['magnitude_estimate', 'reference_plays', 'stimulus_plays', 'response_ms',
                   'reference_listen_time_s', 'comparison_listen_time_s']
    vars_for_template = staticmethod(context)

    @staticmethod
    def is_displayed(player):
        return eligible(player) and trial(player)['kind'] in ('estimate', 'reference_check', 'repeat')

    @staticmethod
    def error_message(player, values):
        if not values['reference_plays'] or not values['stimulus_plays']:
            return 'Play both sounds before entering your estimate.'

    @staticmethod
    def before_next_page(player, timeout_happened):
        t = trial(player)
        if t['kind'] == 'reference_check':
            player.attention_pass = player.magnitude_estimate == t['expected']
        player.trial_completed = True


class Attention(Page):
    form_model = 'player'
    form_fields = ['attention_answer', 'reference_plays', 'stimulus_plays', 'response_ms']
    vars_for_template = staticmethod(context)

    @staticmethod
    def is_displayed(player):
        return eligible(player) and trial(player)['kind'] == 'attention'

    @staticmethod
    def before_next_page(player, timeout_happened):
        player.attention_pass = player.attention_answer.strip().casefold() == trial(player)['expected'].casefold()
        player.trial_completed = True


class StateFeedback(Page):
    form_model = 'player'
    form_fields = STATE_FEEDBACK_FIELDS

    @staticmethod
    def is_displayed(player):
        if not eligible(player):
            return False
        schedule = player.participant.schedule
        return (player.round_number == len(schedule) or
                trial(player)['state_order'] != schedule[player.round_number]['state_order'])

    @staticmethod
    def vars_for_template(player):
        return dict(state_label=DIMENSIONS[state_key(trial(player)['dimension'])][0],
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
            base_id=manifest.get('base_id', ''), manifest_version=manifest.get('version', ''),
            manifest_hash=p.session.manifest_hash, is_mock=False, is_demo=p.session.config.get('demo', False))
        for key in ['magnitude_estimate', 'attention_pass', 'trial_completed', 'reference_plays', 'stimulus_plays',
                    'reference_listen_time_s', 'comparison_listen_time_s', 'response_ms',
                    *STATE_FEEDBACK_FIELDS]:
            t[key] = p.field_maybe_none(key)
        t.update(p.participant.profile or {})
        yield [t.get(key, '') for key in CSV_FIELDS]


page_sequence = [Estimate, Attention, StateFeedback, StateTransition]
