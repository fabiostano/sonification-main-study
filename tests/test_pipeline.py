import copy
import csv
import io
import json
import math
import random
import unittest
from collections import Counter
from design import load_manifest, schedule, N_ROUNDS, CSV_FIELDS, DIMENSIONS, ACOUSTICS, STATE_PAIRS
from settings import SESSION_CONFIGS
from mock_data import generate
from analysis import analyze, fit, read_csv


class PipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest=load_manifest()

    def test_balance_and_schedule(self):
        for pair in STATE_PAIRS:
            for i, order in enumerate((pair, pair[::-1])):
                s=schedule(self.manifest,i,random.Random(i),cognitive_states=pair)
                self.assertEqual(len(s),N_ROUNDS)
                self.assertEqual(len(s),24)
                self.assertEqual({r['state_pair'] for r in s},{'__'.join(pair)})
                estimates=[r for r in s if r['kind']=='estimate']
                self.assertEqual([r['cognitive_state'] for r in estimates], [order[0]]*10 + [order[1]]*10)
                self.assertEqual([r['block_order'] for r in s if r['kind']=='attention'],[4,8])
                checks = [r for r in s if r['kind']=='reference_check']
                self.assertEqual([r['cognitive_state'] for r in checks], list(order))
                self.assertTrue(all(r['reference_audio'] == r['audio'] and r['expected'] == 100 for r in checks))
                self.assertEqual([r['comparison_number'] for r in s if r['kind'] != 'attention'], list(range(1,23)))
                self.assertEqual(len({r['reference_audio'] for r in estimates}),1)
                for state in pair:
                    for acoustic in ACOUSTICS:
                        trials=[r for r in estimates if r['dimension']==state and r['acoustic']==acoustic]
                        axis=self.manifest['axes'][acoustic]
                        self.assertEqual({r['level_index'] for r in trials},{0,2})
                        self.assertEqual({r['stimulus_id'] for r in trials},
                                         {axis['levels'][0]['stimulus_id'],axis['levels'][-1]['stimulus_id']})
                        self.assertEqual(len(trials),2)

    def test_cohort_configuration_order(self):
        self.assertEqual(list(DIMENSIONS),['focus','effort','mental_fatigue','relaxation','stress','drowsiness'])
        self.assertEqual(len(SESSION_CONFIGS),15)
        self.assertEqual([tuple(c['cognitive_states']) for c in SESSION_CONFIGS],list(STATE_PAIRS))
        self.assertEqual(len({c['name'] for c in SESSION_CONFIGS}),15)
        self.assertEqual(set(Counter(state for pair in STATE_PAIRS for state in pair).values()), {5})
        with self.assertRaises(ValueError):schedule(self.manifest,0,cognitive_states=('stress','stress'))

    def test_fixed_pair_simulation(self):
        rows=generate(self.manifest,5,noise=0,failure_rate=0,dropout_rate=0,cognitive_states=('stress','relaxation'))
        result=analyze(rows)
        self.assertEqual(result['state_counts']['relaxation'],5)
        self.assertEqual(result['state_counts']['stress'],5)
        self.assertEqual(result['pair_counts']['relaxation__stress'],5)
        self.assertEqual(len(result['mappings']),10)
        self.assertEqual(len(result['individual']),50)

    def test_known_endpoint_power_laws(self):
        points=[(i,100*(i/5)**-.7) for i in (2,10)]
        f=fit(points,5)
        self.assertAlmostEqual(f['m'],-.7)
        self.assertAlmostEqual(f['reference_prediction'],100)
        self.assertEqual(f['polarity'],'negative')
        self.assertNotIn('r',f)
        self.assertNotIn('p',f)
        self.assertEqual(fit([(2,100),(8,100)],5)['polarity'],'none')
        self.assertAlmostEqual(fit(points+[(5,100)],5)['m'],-.7)
        zero = fit([(0, 70), (8, 140)], 5)
        self.assertEqual(zero['polarity'], 'positive')
        self.assertAlmostEqual(zero['log_high_low'], math.log(2))
        self.assertIsNone(zero['m'])

    def test_three_level_manifest_runs_same_endpoints(self):
        import tempfile
        from pathlib import Path
        manifest=copy.deepcopy(self.manifest)
        for axis in manifest['axes'].values():
            axis['levels']=[axis['levels'][i] for i in (0,2,4)]
            axis['reference_index']=1
        with tempfile.TemporaryDirectory() as temporary:
            path=Path(temporary)/'stimuli.json'
            path.write_text(json.dumps(manifest),encoding='utf-8')
            self.assertEqual(schedule(load_manifest(path),0,random.Random(1)),
                             schedule(self.manifest,0,random.Random(1)))

    def test_export_roundtrip_and_exclusions(self):
        rows=generate(self.manifest,30,noise=0,failure_rate=0,dropout_rate=0)
        out=io.StringIO();w=csv.DictWriter(out,fieldnames=CSV_FIELDS);w.writeheader();w.writerows(rows)
        parsed=read_csv(out.getvalue());result=analyze(parsed)
        self.assertEqual(len(result['individual']),300)
        self.assertEqual(len(result['mappings']),30)
        self.assertEqual(result['data_type'],'MOCK')
        result2=analyze(parsed+[parsed[0]])
        self.assertEqual(result2['duplicates_removed'],1)
        broken=copy.deepcopy(parsed)
        next(row for row in broken if row['kind']=='attention')['attention_pass']='False'
        self.assertEqual(len(analyze(broken)['exclusions']),10)
        broken=copy.deepcopy(parsed)
        repeat=next(row for row in broken if row['kind']=='reference_check')
        repeat['magnitude_estimate']='90'
        filtered=analyze(broken)
        self.assertEqual(len(filtered['exclusions']),5)
        self.assertEqual({e['mapping_id'].split('__')[0] for e in filtered['exclusions']}, {repeat['cognitive_state']})
        self.assertEqual(next(r for r in filtered['reference_checks'] if r['outcome']=='fail')['error'],-10)
        self.assertEqual(len(analyze(broken,require_attention=False)['individual']),300)
        broken=copy.deepcopy(parsed);broken[0]['magnitude_estimate']='0'
        self.assertEqual(len(analyze(broken)['exclusions']),1)
        broken=copy.deepcopy(parsed);broken[0]['manifest_hash']='different'
        with self.assertRaises(ValueError):analyze(broken)
        with self.assertRaises(ValueError):analyze(parsed+[dict(parsed[0],magnitude_estimate='2')])
        broken=copy.deepcopy(parsed);broken[0]['cognitive_state']='stress'
        with self.assertRaises(ValueError):analyze(broken)
        broken=copy.deepcopy(parsed);broken[0]['design_version']='old-design'
        with self.assertRaisesRegex(ValueError,'older-design'):analyze(broken)
        json.dumps(result,allow_nan=False)

    def test_standard_export_adapter(self):
        records=generate(self.manifest,1,noise=0,failure_rate=0,dropout_rate=0)
        fields=['participant.code','session.code','session.manifest','session.manifest_hash']
        for i in range(1,N_ROUNDS+1):
            fields.extend(f'mapping.{i}.player.{k}' for k in ['trial_json','magnitude_estimate','trial_completed','attention_pass'])
        row={'participant.code':'p','session.code':'s','session.manifest':json.dumps(self.manifest),'session.manifest_hash':records[0]['manifest_hash']}
        for i,r in enumerate(records,1):
            row[f'mapping.{i}.player.trial_json']=json.dumps(r)
            for key in ['magnitude_estimate','trial_completed','attention_pass']:row[f'mapping.{i}.player.{key}']=r[key]
        f=io.StringIO();w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerow(row)
        self.assertEqual(len(analyze(read_csv(f.getvalue()))['individual']),10)

    def test_production_guard(self):
        with self.assertRaisesRegex(ValueError,'Collection blocked'):load_manifest(production=True)


if __name__=='__main__':unittest.main()
