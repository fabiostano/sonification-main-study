from otree.api import Bot, Submission
from . import Feedback, ScreenOut, Thanks, eligible


class PlayerBot(Bot):
    def play_round(self):
        if not eligible(self.player):
            yield Submission(ScreenOut, check_html=False)
            return
        yield Feedback, dict(difficulty=3,intuitiveness=4,strategy='',technical='')
        yield Submission(Thanks, check_html=False)
