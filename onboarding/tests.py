from otree.api import Bot
from . import Consent, EquipmentCorrection, Setup, HeadphoneScreen, Practice
from .headphone_screen import correct_answers, trial_order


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
        expected = correct_answers(trial_order(self.player.participant))
        score = {2: 3, 5: 0, 6: 1, 7: 2}.get(number, 4)
        answers = expected[:score] + ''.join(str(int(answer) % 3 + 1) for answer in expected[score:])
        yield HeadphoneScreen, dict(headphone_screen_answers=answers, huggins_pitch_answer=2)
        if score >= 3:
            yield Practice, dict(practice=200)
