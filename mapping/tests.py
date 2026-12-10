from otree.api import Bot
from . import Estimate, Attention, StateFeedback, StateTransition, trial
from onboarding import eligible


class PlayerBot(Bot):
    def play_round(self):
        if not eligible(self.player):
            return
        t=trial(self.player)
        if self.session.config.get('balanced'):
            assert t['cognitive_state'] in self.player.participant.assigned_state_order
        else:
            assert t['cognitive_state'] in self.session.config['cognitive_states']
            assert t['state_pair'] == '__'.join(self.session.config['cognitive_states'])
        assert t['n_levels'] == 3 and t['n_estimates'] == 2
        if t['kind']=='attention':
            yield Attention, dict(attention_answer=t['expected'],reference_plays=0,stimulus_plays=1,response_ms=9000)
        else:
            assert 'data-playback-field="reference_plays"' in self.html and 'data-playback-field="stimulus_plays"' in self.html
            ratio = t['physical_value'] / t['reference_x'] if t['physical_value'] else .25
            yield Estimate, dict(magnitude_estimate=100 if t['kind'] == 'reference_check' else 100 * ratio ** .6,
                                 reference_plays=1,stimulus_plays=1,response_ms=17000,
                                 reference_listen_time_s=3.0, comparison_listen_time_s=5.0)
        if StateFeedback.is_displayed(self.player):
            yield StateFeedback, dict(state_clarity=7, state_sound_description='A steady sound' if t['state_order']==1 else '',
                                      state_valence=1, state_activation=2, state_desirability=3,
                                      state_usefulness=6, state_controllability=7)
        if StateTransition.is_displayed(self.player):
            yield StateTransition
