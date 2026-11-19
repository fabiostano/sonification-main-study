import json
import math
from otree.api import *
from design import N_ROUNDS, N_BLOCKS, N_ESTIMATES, DIMENSIONS, CSV_FIELDS, load_manifest, digest, schedule


class C(BaseConstants):
    NAME_IN_URL = 'mapping'
    PLAYERS_PER_GROUP = None
    NUM_ROUNDS = N_ROUNDS


class Subsession(BaseSubsession):
    pass


class Group(BaseGroup):
    pass


class Player(BasePlayer):
    trial_json = models.LongStringField()
    magnitude_estimate = models.FloatField(label='What value does this sound represent?')
    attention_answer = models.StringField(label='Enter the word requested in the audio')
    attention_pass = models.BooleanField()
    trial_completed = models.BooleanField(initial=False)
    reference_plays = models.IntegerField(initial=0, min=0)
    stimulus_plays = models.IntegerField(initial=0, min=0)
    response_ms = models.FloatField(initial=0, min=0)


def magnitude_estimate_error_message(player, value):
    if not math.isfinite(value) or value <= 0:
        return 'Enter any positive finite number. Decimals and 100 are allowed; there is no upper limit.'


def response_ms_error_message(player, value):
    if not math.isfinite(value) or value < 0:
        return 'Invalid response duration.'


def creating_session(subsession):
    session = subsession.session
    if subsession.round_number == 1:
        manifest = load_manifest(production=not session.config.get('demo', False))
        state = session.config.get('cognitive_state')
        if state not in DIMENSIONS:
            raise ValueError('Choose a session with a valid cognitive_state treatment.')
        session.manifest = manifest
        session.manifest_hash = digest(manifest)
        for p in subsession.get_players():
            p.participant.schedule = schedule(manifest, p.participant.id_in_session - 1, cognitive_state=state)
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
    label, definition = DIMENSIONS.get(t.get('dimension'), ('Attention check', ''))
    return dict(t=t, label=label, definition=definition, progress=round(100*(player.round_number-1)/N_ROUNDS),
                demo=player.session.config.get('demo', False), n_blocks=N_BLOCKS, n_estimates=N_ESTIMATES)


class BlockIntro(Page):
    @staticmethod
    def is_displayed(player):
        t = trial(player)
        return t['kind'] == 'estimate' and t['sequence_position'] == 1

    vars_for_template = staticmethod(context)


class Estimate(Page):
    form_model = 'player'
    form_fields = ['magnitude_estimate', 'reference_plays', 'stimulus_plays', 'response_ms']
    vars_for_template = staticmethod(context)

    @staticmethod
    def is_displayed(player):
        return trial(player)['kind'] == 'estimate'

    @staticmethod
    def before_next_page(player, timeout_happened):
        player.trial_completed = True


class Attention(Page):
    form_model = 'player'
    form_fields = ['attention_answer', 'reference_plays', 'stimulus_plays', 'response_ms']
    vars_for_template = staticmethod(context)

    @staticmethod
    def is_displayed(player):
        return trial(player)['kind'] == 'attention'

    @staticmethod
    def before_next_page(player, timeout_happened):
        player.attention_pass = player.attention_answer.strip().casefold() == trial(player)['expected'].casefold()
        player.trial_completed = True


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
        for key in ['magnitude_estimate', 'attention_pass', 'trial_completed', 'reference_plays', 'stimulus_plays', 'response_ms']:
            t[key] = p.field_maybe_none(key)
        t.update(p.participant.profile or {})
        yield [t.get(key, '') for key in CSV_FIELDS]


page_sequence = [BlockIntro, Estimate, Attention]
