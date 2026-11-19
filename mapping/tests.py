from otree.api import Bot
from . import BlockIntro, Estimate, Attention, trial


class PlayerBot(Bot):
    def play_round(self):
        t=trial(self.player)
        assert t['cognitive_state'] == self.session.config['cognitive_state']
        assert t['n_levels'] == 5 and t['n_estimates'] == 4
        if t['kind']=='attention':
            yield Attention, dict(attention_answer=t['expected'],reference_plays=0,stimulus_plays=1,response_ms=9000)
        else:
            if t['sequence_position']==1:
                yield BlockIntro
            yield Estimate, dict(magnitude_estimate=100*(t['physical_value']/t['reference_x'])**.6,
                                 reference_plays=1,stimulus_plays=1,response_ms=17000)
