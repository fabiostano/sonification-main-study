"""Export-shaped simulations, never inserted into a collection database."""
import argparse
import csv
import math
import random
from pathlib import Path
from design import CSV_FIELDS, DIMENSIONS, STATE_PAIRS, canonical_pair, comparison_count, load_manifest, digest, schedule


def generate(manifest, n=120, seed=42, noise=.15, failure_rate=.08, dropout_rate=.08, cognitive_states=None):
    pairs = [canonical_pair(cognitive_states)] if cognitive_states is not None else STATE_PAIRS
    rng=random.Random(seed)
    rows=[]
    for i in range(n):
        polarity=rng.choices([1,-1,0], [.68,.20,.12])[0]
        fail=rng.random()<failure_rate
        dropout = rng.random() < dropout_rate
        pair = pairs[i % len(pairs)]
        trial_count = comparison_count(manifest) + len(manifest['attention_checks'])
        drop = rng.randrange(2, trial_count + 1) if dropout else trial_count + 1
        for t in schedule(manifest, i // len(pairs), rng, cognitive_states=pair):
            row=dict(t)
            row.pop('expected',None)
            row.update(session_code=f'MOCK_{seed}_{t["treatment_order"]}',participant_code=f'MOCK_{i+1:04}',
                base_id=manifest['base_id'], manifest_version=manifest['version'],manifest_hash=digest(manifest),
                is_mock=True,is_demo=True,trial_completed=t['trial_index']<drop,
                reference_plays=rng.randint(0,3),stimulus_plays=rng.randint(1,3),response_ms=rng.randint(8500,25000),
                age=rng.randint(18,65),gender='',musical_years=rng.choice([0,0,2,5,10]),listening_device='Headphones',browser_info='synthetic')
            if t['kind']=='attention':
                row['attention_pass']=not fail and t['trial_index']<drop
            elif t['kind']=='reference_check' and row['trial_completed']:
                row['magnitude_estimate'] = 80 if fail else 100
                row['attention_pass'] = not fail
            elif t['kind'] == 'comparison_attention' and row['trial_completed']:
                row['magnitude_estimate'] = 100 if fail else t['comparison_attention_expected']
                row['attention_pass'] = not fail
            elif row['trial_completed']:
                # Deliberately includes opposite polarities and unstructured responses.
                exponent=polarity*(.65 if t['dimension']=='workload' else .4)
                physical_ratio = t['physical_value'] / t['reference_x'] if t['physical_value'] else .25
                row['magnitude_estimate']=100*math.exp(exponent*math.log(physical_ratio)+rng.gauss(0,noise if polarity else .55))
            if t.get('questionnaire_attention_expected') and row['trial_completed']:
                row['questionnaire_attention_answer'] = 3 if fail else t['questionnaire_attention_expected']
            rows.append({key:row.get(key,'') for key in CSV_FIELDS})
    return rows


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--participants',type=int,default=120);p.add_argument('--seed',type=int,default=42)
    p.add_argument('--noise',type=float,default=.15);p.add_argument('--failure-rate',type=float,default=.08)
    p.add_argument('--dropout-rate',type=float,default=.08);p.add_argument('--output',type=Path,default=Path('outputs/mock-reference-check-trials.csv'))
    p.add_argument('--pair', nargs=2, choices=list(DIMENSIONS), help='Generate one pair; omitted = balanced across all 15 pairs')
    args=p.parse_args()
    if args.participants<1 or args.noise<0 or not 0<=args.failure_rate<=1 or not 0<=args.dropout_rate<=1:
        p.error('Invalid simulation parameters')
    if args.pair:
        try:
            canonical_pair(args.pair)
        except ValueError as error:
            p.error(str(error))
    rows=generate(load_manifest(require_audio=False),args.participants,args.seed,args.noise,args.failure_rate,args.dropout_rate,args.pair)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=CSV_FIELDS);writer.writeheader();writer.writerows(rows)
    print(f'Saved {len(rows)} MOCK rows to {args.output}; no database modified.')
