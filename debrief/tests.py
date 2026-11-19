from otree.api import Bot, Submission
from . import Feedback, Thanks


class PlayerBot(Bot):
    def play_round(self):
        yield Feedback, dict(difficulty=3,intuitiveness=4,strategy='',technical='')
        yield Submission(Thanks, check_html=False)
