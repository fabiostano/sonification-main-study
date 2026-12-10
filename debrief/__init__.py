from otree.api import *
from onboarding import eligible
from urllib.parse import urlencode


def prolific_return(player, field):
    code = player.session.config.get(field, '').strip()
    return dict(prolific_url='https://app.prolific.com/submissions/complete?' + urlencode(dict(cc=code))
                if code and not player.session.config.get('demo') else '')


class C(BaseConstants):
    NAME_IN_URL = 'finish'
    PLAYERS_PER_GROUP = None
    NUM_ROUNDS = 1


class Subsession(BaseSubsession):
    pass


class Group(BaseGroup):
    pass


class Player(BasePlayer):
    difficulty = models.IntegerField(choices=range(1, 8), label='How difficult was the task? (1 = very easy, 7 = very difficult)')
    intuitiveness = models.IntegerField(choices=range(1, 8), label='How intuitive were the sound meanings? (1 = not at all, 7 = very intuitive)')
    strategy = models.LongStringField(blank=True, label='How did you interpret the sounds? (optional)')
    technical = models.LongStringField(blank=True, label='Any technical or listening problems? (optional)')


class Feedback(Page):
    form_model = 'player'
    form_fields = ['difficulty', 'intuitiveness', 'strategy', 'technical']
    is_displayed = staticmethod(eligible)

    @staticmethod
    def before_next_page(player, timeout_happened):
        player.participant.finished = True


class Thanks(Page):
    is_displayed = staticmethod(eligible)

    @staticmethod
    def vars_for_template(player):
        return prolific_return(player, 'prolific_completion_code')


class ScreenOut(Page):
    @staticmethod
    def is_displayed(player):
        return not eligible(player)

    @staticmethod
    def vars_for_template(player):
        outcome = player.participant.profile['screening_outcome']
        field = 'prolific_equipment_code' if outcome == 'equipment_ineligible' else 'prolific_declined_code'
        return prolific_return(player, field)


page_sequence = [Feedback, Thanks, ScreenOut]
