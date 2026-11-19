from otree.api import *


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

    @staticmethod
    def before_next_page(player, timeout_happened):
        player.participant.finished = True


class Thanks(Page):
    pass


page_sequence = [Feedback, Thanks]
