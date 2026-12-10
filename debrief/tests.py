from otree.api import Bot, Submission
from . import ScreenOut, Thanks, eligible


class PlayerBot(Bot):
    def play_round(self):
        if not eligible(self.player):
            yield Submission(ScreenOut, check_html=False)
            return
        assert self.player.participant.finished
        yield Submission(Thanks, check_html=False)
