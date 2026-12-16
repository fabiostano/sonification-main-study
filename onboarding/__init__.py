from otree.api import *
from design import DIMENSIONS, PROLIFIC_ID_PATTERN, state_key
from .headphone_screen import TRIAL_COUNT, correct_answers, huggins_order, trial_order


RBD_REFERENCE_AUDIO = 'stimuli/resonant-v2/b5edfebcb7dc036b23c121e4.wav'
RBD_PITCH_LOW_AUDIO = 'stimuli/resonant-v2/727fc18283466b9c07eca242.wav'


def eligible(player):
    profile = player.participant.profile or {}
    return profile.get('screening_outcome') not in ('declined', 'equipment_ineligible', 'headphone_check_failed')


class C(BaseConstants):
    NAME_IN_URL = 'start'
    PLAYERS_PER_GROUP = None
    NUM_ROUNDS = 1


class Subsession(BaseSubsession):
    pass


class Group(BaseGroup):
    pass


class Player(BasePlayer):
    consent = models.BooleanField(choices=[[True, 'I agree'], [False, 'I do not agree']], widget=widgets.RadioSelect)
    prolific_id = models.StringField(blank=True, max_length=64, label='Your Prolific ID',
                                     help_text='Enter the 24-character ID shown in your Prolific account.')
    age = models.IntegerField(min=18, max=120)
    gender = models.StringField(blank=True, label='Gender (optional; you may leave blank)')
    musical_years = models.FloatField(min=0, max=100, label='Years of musical training or practice (0 if none)')
    listening_device = models.StringField(choices=['Headphones', 'External high-quality speakers',
                                                   'Laptop or smartphone speakers', 'Other'], label='Listening device')
    browser_info = models.LongStringField(blank=True)
    audio_ok = models.BooleanField(label='I heard the audio clearly and set a comfortable volume.')
    practice = models.FloatField(label='Your answer')
    browser_audio_output = models.StringField(blank=True, max_length=32)
    equipment_confirmation = models.StringField(choices=[
        ['headphones', 'I am now using headphones.'],
        ['unavailable', 'I do not currently have access to headphones.'],
    ], widget=widgets.RadioSelect)
    headphone_screen_answers = models.StringField(max_length=TRIAL_COUNT)
    huggins_pitch_answer = models.IntegerField(min=1, max=3)


def audio_ok_error_message(player, value):
    if not value:
        return 'Please resolve audio playback before continuing.'


def prolific_id_error_message(player, value):
    prolific_id = (value or '').strip()
    if not prolific_id and player.session.config.get('demo'):
        return
    if not PROLIFIC_ID_PATTERN.fullmatch(prolific_id):
        return 'Please enter your 24-character Prolific ID using letters and numbers.'


def practice_error_message(player, value):
    if value != 300:
        return 'Enter 300. Three times the Reference level of 100 is 3 × 100 = 300.'


class Consent(Page):
    form_model = 'player'
    form_fields = ['consent']

    @staticmethod
    def before_next_page(player, timeout_happened):
        if not player.consent:
            player.participant.profile = dict(screening_outcome='declined')
        elif PROLIFIC_ID_PATTERN.fullmatch(player.participant.label or ''):
            player.prolific_id = player.participant.label


class Setup(Page):
    form_model = 'player'
    form_fields = ['prolific_id', 'musical_years', 'listening_device', 'browser_info', 'browser_audio_output', 'audio_ok']
    is_displayed = staticmethod(eligible)

    @staticmethod
    def vars_for_template(player):
        return dict(volume_audio=RBD_REFERENCE_AUDIO)

    @staticmethod
    def before_next_page(player, timeout_happened):
        player.prolific_id = (player.field_maybe_none('prolific_id') or '').strip()
        player.participant.prolific_id = player.prolific_id
        if player.prolific_id and not player.participant.label:
            player.participant.label = player.prolific_id
        player.participant.profile = {key: player.field_maybe_none(key) for key in
                                      ['musical_years', 'listening_device', 'browser_info', 'browser_audio_output']}


class EquipmentCorrection(Page):
    form_model = 'player'
    form_fields = ['equipment_confirmation', 'browser_audio_output']

    @staticmethod
    def is_displayed(player):
        return eligible(player) and player.participant.profile.get('listening_device') != 'Headphones'

    @staticmethod
    def vars_for_template(player):
        return dict(volume_audio=RBD_REFERENCE_AUDIO)

    @staticmethod
    def before_next_page(player, timeout_happened):
        profile = dict(player.participant.profile, browser_audio_output=player.browser_audio_output)
        if player.equipment_confirmation == 'headphones':
            profile['listening_device'] = 'Headphones'
        else:
            profile['screening_outcome'] = 'equipment_ineligible'
        player.participant.profile = profile


class HeadphoneScreen(Page):
    form_model = 'player'
    form_fields = ['headphone_screen_answers', 'huggins_pitch_answer']
    is_displayed = staticmethod(eligible)

    @staticmethod
    def vars_for_template(player):
        trials = [dict(number=i, huggins=False, tones=[dict(position=j, label=f'Tone {j}',
                       audio=f'stimuli/headphone-screen/{clip}-{j}.wav') for j in range(1, 4)])
                  for i, clip in enumerate(trial_order(player.participant), 1)]
        trials.append(dict(number=TRIAL_COUNT + 1, huggins=True, tones=[
            dict(position=i, label=f'Sound {i}', audio=f'stimuli/headphone-screen/pitch-{clip}.wav')
            for i, clip in enumerate(huggins_order(player.participant), 1)
        ]))
        return dict(trials=trials, trial_count=len(trials))

    @staticmethod
    def error_message(player, values):
        answers = values.get('headphone_screen_answers') or ''
        if len(answers) != TRIAL_COUNT or any(answer not in '123' for answer in answers):
            return f'Choose the quietest tone in all {TRIAL_COUNT} rounds.'

    @staticmethod
    def before_next_page(player, timeout_happened):
        from mapping import assign_balanced_order

        expected = correct_answers(trial_order(player.participant))
        answers = player.headphone_screen_answers
        huggins_target = huggins_order(player.participant).index(2) + 1
        score = sum(a == b for a, b in zip(answers, expected))
        if score >= 3:
            assign_balanced_order(player)
        player.participant.profile = dict(player.participant.profile, headphone_screen_answers=answers,
                                          headphone_screen_correct_answers=expected,
                                          headphone_screen_score=score,
                                          headphone_screen_trial_count=TRIAL_COUNT,
                                          huggins_pitch_answer=player.huggins_pitch_answer,
                                          huggins_pitch_target=huggins_target,
                                          huggins_pitch_correct=player.huggins_pitch_answer == huggins_target)
        if score < 3:
            player.participant.profile = dict(player.participant.profile, screening_outcome='headphone_check_failed')


class Practice(Page):
    form_model = 'player'
    form_fields = ['practice']
    is_displayed = staticmethod(eligible)

    @staticmethod
    def vars_for_template(player):
        estimates = [trial for trial in player.participant.schedule if trial['kind'] == 'estimate']
        label, definition = DIMENSIONS[state_key(estimates[0]['dimension'])]
        return dict(state=label.lower(), definition=definition, tutorial=True,
                    audio_a=RBD_REFERENCE_AUDIO, audio_b=RBD_PITCH_LOW_AUDIO)


page_sequence = [Consent, Setup, EquipmentCorrection, HeadphoneScreen, Practice]
