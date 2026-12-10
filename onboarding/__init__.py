from otree.api import *
from design import DIMENSIONS
from .headphone_screen import TRIAL_COUNT, correct_answers, trial_order


def eligible(player):
    profile = player.participant.profile or {}
    return profile.get('screening_outcome') not in ('declined', 'equipment_ineligible')


def volume_audio(player):
    axis = player.session.manifest['axes']['pitch']
    return axis['levels'][axis['reference_index']]['audio']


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
    age = models.IntegerField(min=18, max=120)
    gender = models.StringField(blank=True, label='Gender (optional; you may leave blank)')
    musical_years = models.FloatField(min=0, max=100, label='Years of musical training (0 if none)')
    listening_device = models.StringField(choices=['Headphones', 'External high-quality speakers',
                                                   'Laptop or smartphone speakers', 'Other'], label='Listening device')
    browser_info = models.LongStringField(blank=True)
    audio_ok = models.BooleanField(label='I heard the audio clearly and set a comfortable volume.')
    practice = models.FloatField(label='If the comparison represents half the reference amount (100), what value should you enter?')
    browser_audio_output = models.StringField(blank=True, max_length=32)
    equipment_confirmation = models.StringField(choices=[
        ['headphones', 'I am now using headphones.'],
        ['unavailable', 'I do not currently have access to headphones.'],
    ], widget=widgets.RadioSelect)
    headphone_screen_answers = models.StringField(max_length=TRIAL_COUNT)


def audio_ok_error_message(player, value):
    if not value:
        return 'Please resolve audio playback before continuing.'


def practice_error_message(player, value):
    if value != 50:
        return 'Half of 100 is 50. Please enter 50 to demonstrate proportional estimation.'


class Consent(Page):
    form_model = 'player'
    form_fields = ['consent']

    @staticmethod
    def before_next_page(player, timeout_happened):
        if not player.consent:
            player.participant.profile = dict(screening_outcome='declined')


class Setup(Page):
    form_model = 'player'
    form_fields = ['age', 'gender', 'musical_years', 'listening_device', 'browser_info', 'browser_audio_output', 'audio_ok']
    is_displayed = staticmethod(eligible)

    @staticmethod
    def vars_for_template(player):
        return dict(volume_audio=volume_audio(player))

    @staticmethod
    def before_next_page(player, timeout_happened):
        player.participant.profile = {key: player.field_maybe_none(key) for key in
                                      ['age', 'gender', 'musical_years', 'listening_device', 'browser_info', 'browser_audio_output']}


class EquipmentCorrection(Page):
    form_model = 'player'
    form_fields = ['equipment_confirmation', 'browser_audio_output']

    @staticmethod
    def is_displayed(player):
        return eligible(player) and player.participant.profile.get('listening_device') != 'Headphones'

    @staticmethod
    def vars_for_template(player):
        return dict(volume_audio=volume_audio(player))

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
    form_fields = ['headphone_screen_answers']
    is_displayed = staticmethod(eligible)

    @staticmethod
    def vars_for_template(player):
        trials = [dict(number=i, tones=[dict(position=j, label=f'Tone {j}',
                       audio=f'stimuli/headphone-screen/{clip}-{j}.wav') for j in range(1, 4)])
                  for i, clip in enumerate(trial_order(player.participant), 1)]
        return dict(trials=trials, trial_count=TRIAL_COUNT)

    @staticmethod
    def error_message(player, values):
        answers = values.get('headphone_screen_answers') or ''
        if len(answers) != TRIAL_COUNT or any(answer not in '123' for answer in answers):
            return f'Choose the quietest tone in all {TRIAL_COUNT} rounds.'

    @staticmethod
    def before_next_page(player, timeout_happened):
        expected = correct_answers(trial_order(player.participant))
        answers = player.headphone_screen_answers
        player.participant.profile = dict(player.participant.profile, headphone_screen_answers=answers,
                                          headphone_screen_correct_answers=expected,
                                          headphone_screen_score=sum(a == b for a, b in zip(answers, expected)),
                                          headphone_screen_trial_count=TRIAL_COUNT)


class Practice(Page):
    form_model = 'player'
    form_fields = ['practice']
    is_displayed = staticmethod(eligible)

    @staticmethod
    def vars_for_template(player):
        estimates = [trial for trial in player.participant.schedule if trial['kind'] == 'estimate']
        label, definition = DIMENSIONS[estimates[0]['dimension']]
        second_label, second_definition = DIMENSIONS[estimates[-1]['dimension']]
        return dict(label=label, definition=definition, second_label=second_label,
                    second_definition=second_definition)


page_sequence = [Consent, Setup, EquipmentCorrection, HeadphoneScreen, Practice]
