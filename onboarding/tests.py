from otree.api import Bot, SubmissionMustFail
from . import Consent, EquipmentCorrection, Setup, HeadphoneScreen, Practice
from . import RBD_REFERENCE_AUDIO, RBD_PITCH_LOW_AUDIO
from .headphone_screen import correct_answers, trial_order


class PlayerBot(Bot):
    def play_round(self):
        number = self.player.participant.id_in_session
        yield Consent, dict(consent=number != 3)
        if number == 3:
            return
        device = 'Headphones' if number == 1 else 'External high-quality speakers'
        assert RBD_REFERENCE_AUDIO in self.html and 'amb_1' not in self.html
        assert 'Your Prolific ID' in self.html
        setup = dict(musical_years=2, listening_device=device, browser_info='oTree bot',
                     browser_audio_output='unavailable', audio_ok=True)
        if not self.session.config.get('demo'):
            yield SubmissionMustFail(Setup, dict(setup, prolific_id=''), error_fields=['prolific_id'])
        yield SubmissionMustFail(Setup, dict(setup, prolific_id='too-short'), error_fields=['prolific_id'])
        prolific_id = f'{number:024d}'
        yield Setup, dict(setup, prolific_id=f' {prolific_id} ')
        assert self.player.participant.prolific_id == prolific_id
        if number != 1:
            assert RBD_REFERENCE_AUDIO in self.html and 'amb_1' not in self.html
            yield EquipmentCorrection, dict(equipment_confirmation='unavailable' if number == 4 else 'headphones',
                                            browser_audio_output='unavailable')
            if number == 4:
                return
        expected = correct_answers(trial_order(self.player.participant))
        score = {2: 3, 5: 0, 6: 1, 7: 2}.get(number, 4)
        answers = expected[:score] + ''.join(str(int(answer) % 3 + 1) for answer in expected[score:])
        yield HeadphoneScreen, dict(headphone_screen_answers=answers, huggins_pitch_answer=2)
        if score >= 3:
            assert RBD_REFERENCE_AUDIO in self.html and RBD_PITCH_LOW_AUDIO in self.html
            assert 'amb_1' not in self.html
            assert self.html.count('Practice round') == 1
            yield SubmissionMustFail(Practice, dict(practice=200), error_fields=['practice'])
            assert '3 × 100 = 300' in self.html
            yield Practice, dict(practice=300)
