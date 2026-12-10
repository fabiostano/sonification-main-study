from otree.api import *
from design import DIMENSIONS, state_key
from .headphone_screen import TRIAL_COUNT, correct_answers, huggins_order, trial_order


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
    huggins_pitch_second_answer = models.IntegerField(min=1, max=3)


def audio_ok_error_message(player, value):
    if not value:
        return 'Please resolve audio playback before continuing.'


def practice_error_message(player, value):
    if value != 200:
        return 'Think about how to express twice the reference amount of 100, then try again.'


class Consent(Page):
    form_model = 'player'
    form_fields = ['consent']

    @staticmethod
    def before_next_page(player, timeout_happened):
        if not player.consent:
            player.participant.profile = dict(screening_outcome='declined')


class Setup(Page):
    form_model = 'player'
    form_fields = ['musical_years', 'listening_device', 'browser_info', 'browser_audio_output', 'audio_ok']
    is_displayed = staticmethod(eligible)

    @staticmethod
    def vars_for_template(player):
        return dict(volume_audio=volume_audio(player))

    @staticmethod
    def before_next_page(player, timeout_happened):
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
    form_fields = ['headphone_screen_answers', 'huggins_pitch_answer', 'huggins_pitch_second_answer']
    is_displayed = staticmethod(eligible)

    @staticmethod
    def vars_for_template(player):
        trials = [dict(number=i, huggins=False, tones=[dict(position=j, label=f'Tone {j}',
                       audio=f'stimuli/headphone-screen/{clip}-{j}.wav') for j in range(1, 4)])
                  for i, clip in enumerate(trial_order(player.participant), 1)]
        for round_number in (1, 2):
            trials.append(dict(number=TRIAL_COUNT + round_number, huggins=True, tones=[
                dict(position=i, label=f'Sound {i}', audio=f'stimuli/headphone-screen/pitch-{clip}.wav')
                for i, clip in enumerate(huggins_order(player.participant, round_number), 1)
            ]))
        return dict(trials=trials, trial_count=len(trials))

    @staticmethod
    def error_message(player, values):
        answers = values.get('headphone_screen_answers') or ''
        if len(answers) != TRIAL_COUNT or any(answer not in '123' for answer in answers):
            return f'Choose the quietest tone in all {TRIAL_COUNT} rounds.'

    @staticmethod
    def before_next_page(player, timeout_happened):
        expected = correct_answers(trial_order(player.participant))
        answers = player.headphone_screen_answers
        huggins_target = huggins_order(player.participant).index(2) + 1
        huggins_second_target = huggins_order(player.participant, 2).index(5) + 1
        player.participant.profile = dict(player.participant.profile, headphone_screen_answers=answers,
                                          headphone_screen_correct_answers=expected,
                                          headphone_screen_score=sum(a == b for a, b in zip(answers, expected)),
                                          headphone_screen_trial_count=TRIAL_COUNT,
                                          huggins_pitch_answer=player.huggins_pitch_answer,
                                          huggins_pitch_target=huggins_target,
                                          huggins_pitch_correct=player.huggins_pitch_answer == huggins_target,
                                          huggins_pitch_second_answer=player.huggins_pitch_second_answer,
                                          huggins_pitch_second_target=huggins_second_target,
                                          huggins_pitch_second_correct=player.huggins_pitch_second_answer == huggins_second_target)


class Practice(Page):
    form_model = 'player'
    form_fields = ['practice']
    is_displayed = staticmethod(eligible)

    @staticmethod
    def vars_for_template(player):
        estimates = [trial for trial in player.participant.schedule if trial['kind'] == 'estimate']
        label, definition = DIMENSIONS[state_key(estimates[0]['dimension'])]
        return dict(label=label, definition=definition, tutorial=True,
                    audio_a='stimuli/tutorial/amb_1-reference.wav',
                    audio_b='stimuli/tutorial/amb_1-pitch-low.wav')


page_sequence = [Consent, Setup, EquipmentCorrection, HeadphoneScreen, Practice]
