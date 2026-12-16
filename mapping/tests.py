from otree.api import Bot
from . import Estimate, Attention, StateFeedback, StateTransition, trial
from onboarding import eligible


class PlayerBot(Bot):
    def play_round(self):
        if not eligible(self.player):
            return
        t=trial(self.player)
        if not t:
            return
        if self.session.config.get('balanced'):
            assert t['cognitive_state'] in self.player.participant.assigned_state_order
        else:
            assert t['cognitive_state'] in self.session.config['cognitive_states']
            assert t['state_pair'] == '__'.join(self.session.config['cognitive_states'])
        assert t['n_levels'] == 3 and t['n_estimates'] == 2
        if t['kind']=='attention':
            assert 'This is an attention check. Please listen' in self.html
            yield Attention, dict(attention_answer=t['expected'],reference_plays=0,stimulus_plays=1,response_ms=9000)
        elif t['kind'] == 'comparison_attention':
            assert 'This is an attention check. Please play both sounds and enter 500.' in self.html
            assert t['audio'] == t['reference_audio'] and self.html.count(t['audio']) == 2
            assert 'If both sounds have the same perceived' not in self.html
            yield Estimate, dict(magnitude_estimate=500 if t['state_order'] == 1 else 100,
                                 reference_plays=1, stimulus_plays=1, response_ms=17000,
                                 reference_listen_time_s=3.0, comparison_listen_time_s=5.0)
        else:
            assert 'data-playback-field="reference_plays"' in self.html and 'data-playback-field="stimulus_plays"' in self.html
            ratio = t['physical_value'] / t['reference_x'] if t['physical_value'] else .25
            yield Estimate, dict(magnitude_estimate=100 if t['kind'] == 'reference_check' else 100 * ratio ** .6,
                                 reference_plays=1,stimulus_plays=1,response_ms=17000,
                                 reference_listen_time_s=3.0, comparison_listen_time_s=5.0)
        if StateFeedback.is_displayed(self.player):
            assert 'state_sound_description' not in self.html
            answers = dict(state_clarity=7, bodily_salience=1, mental_salience=2, valence=3,
                           controllability=4, arousal=5, desired_intensity=6, usefulness=7)
            if t.get('questionnaire_attention_expected') is not None:
                target = t['questionnaire_attention_expected']
                assert f'This is an attention check. Please select {target}.' in self.html
                answers['questionnaire_attention_answer'] = target if t['state_order'] == 1 else 3
            yield StateFeedback, answers
        if StateTransition.is_displayed(self.player):
            yield StateTransition
