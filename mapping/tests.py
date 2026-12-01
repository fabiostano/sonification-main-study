from otree.api import Bot
from . import Estimate, Attention, trial


class PlayerBot(Bot):
    def play_round(self):
        t=trial(self.player)
        revision = '3' if t['kind'] == 'attention' else '4'
        assert f'study.css?v=playback-{revision}' in self.html
        assert t['cognitive_state'] in self.session.config['cognitive_states']
        assert t['state_pair'] == '__'.join(self.session.config['cognitive_states'])
        assert t['n_levels'] == 3 and t['n_estimates'] == 2
        if t['kind']=='attention':
            yield Attention, dict(attention_answer=t['expected'],reference_plays=0,stimulus_plays=1,response_ms=9000)
        else:
            ratio = t['physical_value'] / t['reference_x'] if t['physical_value'] else .25
            yield Estimate, dict(magnitude_estimate=100 if t['kind'] == 'reference_check' else 100 * ratio ** .6,
                                 reference_plays=1,stimulus_plays=1,response_ms=17000)
