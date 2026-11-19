from otree.api import Bot
from . import Consent, Setup, Practice


class PlayerBot(Bot):
    def play_round(self):
        yield Consent, dict(consent=True)
        yield Setup, dict(age=30,gender='',musical_years=2,listening_device='Headphones',browser_info='oTree bot',audio_ok=True)
        yield Practice, dict(practice=50)
