import copy
import csv
import io
import json
import math
import random
import unittest
from collections import Counter
from design import load_manifest, schedule, N_ROUNDS, CSV_FIELDS, DIMENSIONS, ACOUSTICS, REFERENCE_INDEX
from settings import SESSION_CONFIGS
from mock_data import generate
from analysis import analyze, fit, read_csv


class PipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest=load_manifest()

    def test_balance_and_schedule(self):
        counts=Counter()
        for i in range(25):
            state=list(DIMENSIONS)[i % 5]
            s=schedule(self.manifest,i,random.Random(i),cognitive_state=state)
            self.assertEqual(len(s),N_ROUNDS)
            self.assertEqual(len(s),22)
            self.assertEqual({r['cognitive_state'] for r in s},{state})
            self.assertEqual({r['dimension'] for r in s},{state})
            estimates=[r for r in s if r['kind']=='estimate']
            self.assertEqual(len(estimates),20)
            self.assertEqual({r['acoustic'] for r in estimates},set(ACOUSTICS))
            self.assertEqual([r['trial_index'] for r in s if r['kind']=='attention'],[9,18])
            for acoustic in ACOUSTICS:
                trials=[r for r in estimates if r['acoustic']==acoustic]
                self.assertEqual({r['level_index'] for r in trials},{0,1,3,4})
                self.assertEqual(len({r['reference_audio'] for r in trials}),1)
            for r in estimates:
                self.assertNotEqual(r['level_index'],REFERENCE_INDEX)
                if r['sequence_position']==1:
                    self.assertNotIn(r['level_index'],(0,4));counts[r['mapping_id']]+=1
        self.assertEqual(len(counts),25)
        self.assertEqual(set(counts.values()),{5})

    def test_cohort_configuration_order(self):
        expected=['focus','effort','relaxation','mental_fatigue','drowsiness']
        for demo in [True,False]:
            self.assertEqual([c['cognitive_state'] for c in SESSION_CONFIGS if c['demo']==demo],expected)
        with self.assertRaises(ValueError):schedule(self.manifest,0,cognitive_state='stress')

    def test_fixed_state_simulation(self):
        rows=generate(self.manifest,5,noise=0,failure_rate=0,dropout_rate=0,cognitive_state='relaxation')
        result=analyze(rows)
        self.assertEqual(result['state_counts']['relaxation'],5)
        self.assertEqual(len(result['mappings']),5)
        self.assertEqual(len(result['individual']),25)

    def test_known_power_laws_and_thresholds(self):
        points=[(i,100*(i/5)**-.7) for i in range(1,11) if i!=5]
        f=fit(points,5)
        self.assertAlmostEqual(f['m'],-.7)
        self.assertAlmostEqual(f['reference_prediction'],100)
        self.assertEqual(f['polarity'],'negative')
        self.assertAlmostEqual(f['r_critical'],.666383605,places=6)
        self.assertAlmostEqual(fit(points+[(5,100)],5)['r_critical'],.631896864,places=6)
        self.assertEqual(fit([(i,100) for i in range(1,10)],5)['polarity'],'none')
        four=fit([(x,100*(x/3)**.7) for x in [1,2,4,8]],3)
        self.assertAlmostEqual(four['m'],.7)
        self.assertAlmostEqual(four['r_critical'],.95)

    def test_export_roundtrip_and_exclusions(self):
        rows=generate(self.manifest,30,noise=0,failure_rate=0,dropout_rate=0)
        out=io.StringIO();w=csv.DictWriter(out,fieldnames=CSV_FIELDS);w.writeheader();w.writerows(rows)
        parsed=read_csv(out.getvalue());result=analyze(parsed)
        self.assertEqual(len(result['individual']),150)
        self.assertEqual(len(result['mappings']),25)
        self.assertEqual(result['data_type'],'MOCK')
        result2=analyze(parsed+[parsed[0]])
        self.assertEqual(result2['duplicates_removed'],1)
        broken=copy.deepcopy(parsed);broken[8]['attention_pass']='False'
        self.assertEqual(len(analyze(broken)['exclusions']),5)
        broken=copy.deepcopy(parsed);broken[0]['magnitude_estimate']='0'
        self.assertEqual(len(analyze(broken)['exclusions']),1)
        broken=copy.deepcopy(parsed);broken[0]['manifest_hash']='different'
        with self.assertRaises(ValueError):analyze(broken)
        with self.assertRaises(ValueError):analyze(parsed+[dict(parsed[0],magnitude_estimate='2')])
        broken=copy.deepcopy(parsed);broken[0]['cognitive_state']='effort'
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
        self.assertEqual(len(analyze(read_csv(f.getvalue()))['individual']),5)

    def test_production_guard(self):
        with self.assertRaisesRegex(ValueError,'Collection blocked'):load_manifest(production=True)


if __name__=='__main__':unittest.main()
