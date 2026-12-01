from otree.api import *
from design import DIMENSIONS


class C(BaseConstants):
    NAME_IN_URL = 'start'
    PLAYERS_PER_GROUP = None
    NUM_ROUNDS = 1


class Subsession(BaseSubsession):
    pass


class Group(BaseGroup):
    pass


class Player(BasePlayer):
    consent = models.BooleanField(label='I am at least 18, have read the information above, and voluntarily agree to participate.')
    age = models.IntegerField(min=18, max=120)
    gender = models.StringField(blank=True, label='Gender (optional; you may leave blank)')
    musical_years = models.FloatField(min=0, max=100, label='Years of musical training (0 if none)')
    listening_device = models.StringField(choices=['Headphones', 'Earphones', 'Speakers'], label='Listening device')
    browser_info = models.LongStringField(blank=True)
    audio_ok = models.BooleanField(label='I heard the audio clearly and set a comfortable volume.')
    practice = models.FloatField(label='If the comparison represents half the reference amount (100), what value should you enter?')


def consent_error_message(player, value):
    if not value:
        return 'Consent is required to continue. You may close this page to decline.'


def audio_ok_error_message(player, value):
    if not value:
        return 'Please resolve audio playback before continuing.'


def practice_error_message(player, value):
    if value != 50:
        return 'Half of 100 is 50. Please enter 50 to demonstrate proportional estimation.'


class Consent(Page):
    form_model = 'player'
    form_fields = ['consent']


class Setup(Page):
    form_model = 'player'
    form_fields = ['age', 'gender', 'musical_years', 'listening_device', 'browser_info', 'audio_ok']

    @staticmethod
    def vars_for_template(player):
        axis = player.session.manifest['axes']['pitch']
        return dict(audio=axis['levels'][axis['reference_index']]['audio'])

    @staticmethod
    def before_next_page(player, timeout_happened):
        player.participant.profile = {key: player.field_maybe_none(key) for key in ['age', 'gender', 'musical_years', 'listening_device', 'browser_info']}


class Practice(Page):
    form_model = 'player'
    form_fields = ['practice']

    @staticmethod
    def vars_for_template(player):
        estimates = [trial for trial in player.participant.schedule if trial['kind'] == 'estimate']
        label, definition = DIMENSIONS[estimates[0]['dimension']]
        second_label, second_definition = DIMENSIONS[estimates[-1]['dimension']]
        return dict(label=label, definition=definition, second_label=second_label,
                    second_definition=second_definition)


page_sequence = [Consent, Setup, Practice]
