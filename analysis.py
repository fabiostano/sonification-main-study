"""CSV normalization and polarity-specific log-log analysis. No database writes."""
import argparse
import ast
import csv
import io
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
from scipy.special import stdtr, stdtrit
from design import DESIGN_VERSION, DIMENSIONS, ACOUSTICS, N_ESTIMATES


def truth(value):
    return str(value).strip().lower() in ('true', '1', 'yes')


def read_csv(text):
    reader = csv.DictReader(io.StringIO(text.lstrip('\ufeff')))
    fields = reader.fieldnames or []
    if 'trial_index' in fields and 'participant_code' in fields:
        return list(reader)
    # oTree standard app-long and combined-wide exports store the immutable
    # trial snapshot in mapping[.round].player.trial_json.
    snapshots = [f for f in fields if re.fullmatch(r'(?:mapping\.)?(?:\d+\.)?player\.trial_json', f)]
    if not snapshots:
        raise ValueError('Unsupported CSV. Use mapping custom export (recommended), mapping app export, or combined oTree CSV.')
    rows = []
    for source in reader:
        for column in snapshots:
            if not source.get(column):
                continue
            prefix = column[:-len('trial_json')]
            t = json.loads(source[column])
            t.update(participant_code=source.get('participant.code', ''), participant_label=source.get('participant.label',''), session_code=source.get('session.code', ''))
            for name in ['magnitude_estimate', 'attention_pass', 'trial_completed', 'reference_plays', 'stimulus_plays', 'response_ms']:
                t[name] = source.get(prefix + name, '')
            # Exported session fields preserve stimulus provenance.
            raw_manifest = source.get('session.manifest')
            if not raw_manifest and not t.get('manifest_hash'):
                raise ValueError('Standard export has no session.manifest. Use the mapping custom export to retain provenance.')
            if not t.get('manifest_hash'):
                try:
                    manifest = json.loads(raw_manifest)
                except json.JSONDecodeError:
                    # oTree may export session dict fields using Python repr.
                    manifest = ast.literal_eval(raw_manifest)
                t.update(base_id=manifest['base_id'], manifest_version=manifest['version'],
                         manifest_hash=source.get('session.manifest_hash', ''), is_demo=manifest.get('status') != 'approved', is_mock=False)
            rows.append(t)
    return rows


def fit(points, reference_x):
    x = np.log([p[0] / reference_x for p in points])
    y = np.log([p[1] / 100 for p in points])
    n = len(x)
    if n < 3 or np.ptp(x) == 0:
        raise ValueError('At least three distinct physical levels are needed.')
    critical = float(stdtrit(n - 2, .975))
    rcrit = math.sqrt(critical**2 / (critical**2 + n - 2))
    if np.ptp(y) < 1e-14:
        slope, intercept, r, p = 0., float(y.mean()), 0., 1.
    else:
        dx, dy = x - x.mean(), y - y.mean()
        slope = float(np.dot(dx, dy) / np.dot(dx, dx))
        intercept = float(y.mean() - slope*x.mean())
        r = float(np.clip(np.dot(dx,dy) / math.sqrt(float(np.dot(dx,dx)*np.dot(dy,dy))), -1, 1))
        p = 0. if abs(r) >= 1 else float(2*stdtr(n-2, -abs(r)*math.sqrt((n-2)/(1-r*r))))
    log_b = math.log(100) + intercept - slope * math.log(reference_x)
    return dict(n=n, m=slope, log_b=log_b, b=math.exp(log_b) if abs(log_b)<700 else None,
                r=r, p=p, r_critical=rcrit, reference_prediction=100*math.exp(intercept) if abs(intercept)<700 else None,
                polarity='positive' if r>rcrit else 'negative' if r < -rcrit else 'none')


def analyze(rows, include_reference=False, require_attention=True):
    if not rows:
        raise ValueError('No trial records found.')
    if any(r.get('design_version') != DESIGN_VERSION for r in rows):
        raise ValueError('This dashboard requires five-level between-state exports. Keep older-design data separate.')
    cohorts = {(str(r.get('manifest_hash','')), truth(r.get('is_mock')), truth(r.get('is_demo'))) for r in rows}
    if len(cohorts) != 1 or not next(iter(cohorts))[0]:
        raise ValueError('Analyze one manifest and one data type at a time. Mixed real/mock/demo records are not pooled.')
    seen, unique, duplicate_count = {}, [], 0
    for r in rows:
        if not r.get('participant_code') or not r.get('session_code') or not r.get('trial_index'):
            raise ValueError('Each record requires session, participant and trial identifiers.')
        key = (r['session_code'], r['participant_code'], str(r['trial_index']))
        signature = json.dumps(r, sort_keys=True)
        if key in seen:
            if seen[key] != signature:
                raise ValueError(f'Conflicting duplicate trial: {key}')
            duplicate_count += 1
            continue
        seen[key] = signature
        unique.append(r)
    participants = defaultdict(list)
    for r in unique:
        participants[(r['session_code'], r['participant_code'])].append(r)
    individual, exclusions, mapping_rows, assigned = [], [], defaultdict(list), defaultdict(set)
    mapping_metadata = {}
    for pid, records in participants.items():
        states = {r.get('cognitive_state') for r in records}
        if len(states) != 1 or next(iter(states)) not in DIMENSIONS:
            raise ValueError('Each participant must have exactly one valid cognitive-state treatment.')
        state = next(iter(states))
        if any(r.get('dimension') != state for r in records):
            raise ValueError('Trial dimension differs from the assigned cognitive state.')
        checks = [r for r in records if r.get('kind') == 'attention']
        attention_ok = len(checks)==2 and all(truth(r.get('trial_completed')) and truth(r.get('attention_pass')) for r in checks)
        grouped = defaultdict(list)
        for r in records:
            if r.get('kind') == 'estimate':
                if r.get('acoustic') not in ACOUSTICS or r.get('mapping_id') != f"{state}__{r.get('acoustic')}":
                    raise ValueError('Invalid acoustic characteristic or mapping identity.')
                grouped[r['mapping_id']].append(r)
                assigned[r['mapping_id']].add(pid)
                metadata = {key:r.get(key,'') for key in ['unit','parameter_definition','base_id']}
                if r['mapping_id'] in mapping_metadata and mapping_metadata[r['mapping_id']] != metadata:
                    raise ValueError('Inconsistent parameter metadata within a mapping.')
                mapping_metadata[r['mapping_id']] = metadata
        for mapping_id, trials in grouped.items():
            reason = None
            if require_attention and not attention_ok:
                reason = 'attention failed or incomplete'
            elif len(trials)!=N_ESTIMATES or not all(truth(r.get('trial_completed')) for r in trials):
                reason = 'mapping incomplete (four completed estimates required)'
            try:
                points = [(float(r['physical_value']), float(r['magnitude_estimate'])) for r in trials]
                refs = {float(r['reference_x']) for r in trials}
                if len(refs)!=1 or any(not math.isfinite(v) or v<=0 for v in refs) or any(not math.isfinite(v) or v<=0 for point in points for v in point):
                    reason = reason or 'nonpositive, nonfinite or inconsistent values'
                if len({x for x,y in points}) != N_ESTIMATES:
                    reason = reason or 'duplicate or missing physical levels'
                reference_x = next(iter(refs))
                if reference_x in {x for x,y in points}:
                    reason = reason or 'assigned reference incorrectly included as an estimate'
            except (KeyError, ValueError, TypeError, StopIteration):
                reason = reason or 'invalid numeric metadata/response'
            if reason:
                exclusions.append(dict(session=pid[0], participant=pid[1], mapping_id=mapping_id, reason=reason))
                continue
            fit_points = points + ([(reference_x,100)] if include_reference else [])
            fitted = fit(fit_points, reference_x)
            entry = dict(session=pid[0], participant=pid[1], mapping_id=mapping_id,
                         reference_x=reference_x, points=points, **fitted)
            individual.append(entry)
            mapping_rows[mapping_id].append(entry)
    summaries = []
    mapping_order = [f'{state}__{acoustic}' for state in DIMENSIONS for acoustic in ACOUSTICS]
    for mapping_id in sorted(assigned, key=mapping_order.index):
        entries = mapping_rows[mapping_id]
        counts = Counter(e['polarity'] for e in entries)
        n = len(entries)
        polarized = counts['positive']+counts['negative']
        majority = 'tie' if counts['positive']==counts['negative'] else ('positive' if counts['positive']>counts['negative'] else 'negative')
        groups = {}
        for polarity in ['positive','negative']:
            members = [e for e in entries if e['polarity']==polarity]
            if not members:
                continue
            if len({e['reference_x'] for e in members}) != 1:
                raise ValueError('Inconsistent physical reference within a mapping.')
            by_level = defaultdict(list)
            for e in members:
                for x,y in e['points']:
                    by_level[x].append(y)
            if len(by_level)!=N_ESTIMATES or any(len(values)!=len(members) for values in by_level.values()):
                raise ValueError('Stimulus levels differ between participants within a mapping.')
            means = [(x, math.exp(sum(math.log(y) for y in values)/len(values))) for x,values in sorted(by_level.items())]
            ref = members[0]['reference_x']
            groups[polarity] = dict(points=means, participants=len(members), **fit(means+([(ref,100)] if include_reference else []), ref))
        prop = polarized/n if n else None
        unanimity_all = max(counts['positive'],counts['negative'])/n if n else None
        unanimity_pol = max(counts['positive'],counts['negative'])/polarized if polarized else None
        majority_fit = abs(groups[majority]['r']) if majority in groups else None
        conditional = bool(unanimity_pol is not None and unanimity_pol>.7 and majority_fit is not None and majority_fit>.8)
        summaries.append(dict(mapping_id=mapping_id, **mapping_metadata[mapping_id], N_assigned=len(assigned[mapping_id]), N=n,
            N_excluded=len(assigned[mapping_id])-n, N_positive=counts['positive'], N_negative=counts['negative'], N_none=counts['none'],
            polarity_proportion=prop, unanimity_all=unanimity_all, unanimity_pol=unanimity_pol,
            majority=majority, aggregate_abs_r=majority_fit,
            effectiveness_1=conditional and prop is not None and prop>.6, effectiveness_2=conditional, groups=groups))
    cohort = next(iter(cohorts))
    return dict(data_type='MOCK' if cohort[1] else 'DEMO' if cohort[2] else 'REAL', manifest_hash=cohort[0],
        design_version=DESIGN_VERSION,
        state_counts={state:sum(records[0].get('cognitive_state') == state for records in participants.values()) for state in DIMENSIONS},
        participants=len(participants), trials=len(unique), duplicates_removed=duplicate_count,
        include_reference=include_reference, require_attention=require_attention, individual=individual,
        exclusions=exclusions, mappings=summaries,
        notes=['Default: four observed responses per mapping; assigned reference excluded.',
               'One cognitive-state treatment per participant; all five acoustic characteristics within participant.',
               'Four responses require |r| > .95 for significant polarity. Nonsignificance does not establish absence of interpretation.',
               'Two-tailed Pearson alpha=.05, df=n-2; no multiple-testing correction (exploratory).',
               'Effectiveness uses majority-polarity aggregate; ties fail. Thresholds are exploratory.',
               'N uses complete, quality-eligible participant mappings; N_assigned and exclusions reported separately.',
               'Client playback starts and response times are descriptive, not proof of listening.'])


def write_outputs(result, directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    (directory/'analysis.json').write_text(json.dumps(result, indent=2, allow_nan=False), encoding='utf-8')
    for filename, records in [('individual-fits.csv', [{k:v for k,v in r.items() if k!='points'} for r in result['individual']]),
                              ('mapping-summary.csv', [{k:v for k,v in r.items() if k!='groups'} for r in result['mappings']]),
                              ('exclusions.csv', result['exclusions']),
                              ('group-fits.csv', [dict(mapping_id=m['mapping_id'], group=g, **{k:v for k,v in values.items() if k!='points'}) for m in result['mappings'] for g,values in m['groups'].items()])]:
        with (directory/filename).open('w',newline='',encoding='utf-8') as f:
            if records:
                writer=csv.DictWriter(f,fieldnames=list(records[0]));writer.writeheader();writer.writerows(records)


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('csv',type=Path)
    parser.add_argument('--output',default='outputs/analysis')
    parser.add_argument('--include-reference',action='store_true')
    parser.add_argument('--ignore-attention',action='store_true')
    args=parser.parse_args()
    result=analyze(read_csv(args.csv.read_text(encoding='utf-8-sig')), args.include_reference, not args.ignore_attention)
    write_outputs(result,args.output)
    print(f"{result['data_type']}: {result['participants']} participants, {len(result['individual'])} fitted mappings, {len(result['exclusions'])} exclusions. Saved to {args.output}")
