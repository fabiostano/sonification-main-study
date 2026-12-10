from otree.api import Bot
from . import Consent, EquipmentCorrection, Setup, HeadphoneScreen, Practice


class PlayerBot(Bot):
    def play_round(self):
        number = self.player.participant.id_in_session
        yield Consent, dict(consent=number != 3)
        if number == 3:
            return
        device = 'Headphones' if number == 1 else 'External high-quality speakers'
        yield Setup, dict(musical_years=2,listening_device=device,browser_info='oTree bot',
                          browser_audio_output='unavailable',audio_ok=True)
        if number != 1:
            yield EquipmentCorrection, dict(equipment_confirmation='unavailable' if number == 4 else 'headphones',
                                            browser_audio_output='unavailable')
            if number == 4:
                return
        yield HeadphoneScreen, dict(headphone_screen_answers='1231', huggins_pitch_answer=2, huggins_pitch_second_answer=3)
        yield Practice, dict(practice=200)
