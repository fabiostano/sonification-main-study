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
from design import DESIGN_VERSION, DIMENSIONS, ACOUSTICS, ENDPOINTS, N_ESTIMATES, STATE_PAIRS
from design import PROLIFIC_ID_PATTERN, STATE_FEEDBACK_FIELDS, state_key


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
            label = t['participant_label'] or ''
            t['prolific_id'] = source.get('participant.prolific_id') or (
                label if PROLIFIC_ID_PATTERN.fullmatch(label) else '')
            for name in ['magnitude_estimate', 'attention_pass', 'trial_completed', 'reference_plays', 'stimulus_plays',
                         'reference_listen_time_s', 'comparison_listen_time_s', 'response_ms',
                         *STATE_FEEDBACK_FIELDS]:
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
    ordered = sorted(points)
    y = np.log([p[1] for p in ordered]) - math.log(100)
    n = len(ordered)
    if n < 2 or ordered[-1][0] == ordered[0][0]:
        raise ValueError('At least two distinct physical levels are needed.')
    contrast = float(y[-1] - y[0])
    result = dict(n=n, log_high_low=contrast,
                  polarity='positive' if contrast > 0 else 'negative' if contrast < 0 else 'none')
    if ordered[0][0] == 0:
        return dict(**result, m=None, log_b=None, b=None, reference_prediction=None)
    x = np.log([p[0] for p in ordered]) - math.log(reference_x)
    dx, dy = x - x.mean(), y - y.mean()
    slope = float(np.dot(dx, dy) / np.dot(dx, dx))
    intercept = float(y.mean() - slope*x.mean())
    log_b = math.log(100) + intercept - slope * math.log(reference_x)
    return dict(**result, m=slope, log_b=log_b, b=math.exp(log_b) if abs(log_b)<700 else None,
                reference_prediction=100*math.exp(intercept) if abs(intercept)<700 else None)


def analyze(rows, include_reference=False, require_attention=True):
    if not rows:
        raise ValueError('No trial records found.')
    if any(r.get('design_version') != DESIGN_VERSION for r in rows):
        raise ValueError('This dashboard requires paired-state endpoint exports. Keep older-design data separate.')
    rows = [dict(row, **{field: '__'.join(map(state_key, row[field].split('__')))
                         for field in ('dimension', 'cognitive_state', 'state_pair', 'mapping_id')
                         if row.get(field)}) for row in rows]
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
    pair_lookup = {'__'.join(pair): pair for pair in STATE_PAIRS}
    pair_counts, state_counts = Counter(), Counter()
    reference_checks = []
    repeat_checks = []
    for pid, records in participants.items():
        pairs = {r.get('state_pair') for r in records}
        if len(pairs) != 1 or next(iter(pairs)) not in pair_lookup:
            raise ValueError('Each participant must have one valid cognitive-state pair.')
        pair_id = next(iter(pairs))
        pair = pair_lookup[pair_id]
        state_order = {(str(r.get('state_order')), r.get('cognitive_state')) for r in records}
        valid_orders = [{('1', a), ('2', b)} for a, b in (pair, pair[::-1])]
        if not any(state_order <= order for order in valid_orders):
            raise ValueError('Trial states or presentation order differ from the assigned pair.')
        if any(r.get('dimension') != r.get('cognitive_state') for r in records):
            raise ValueError('Trial dimension differs from the trial’s cognitive state.')
        pair_counts[pair_id] += 1
        state_counts.update(pair)
        checks = [r for r in records if r.get('kind') == 'attention']
        expected_spoken_checks = 1 if any(r.get('questionnaire_attention_expected') for r in records) else 2
        attention_ok = len(checks) == expected_spoken_checks and all(
            truth(r.get('trial_completed')) and truth(r.get('attention_pass')) for r in checks)
        reference_ok = {}
        trials_by_index = {int(r['trial_index']): r for r in records}
        for state in pair:
            low_pitch_repeats = [r for r in records if r.get('kind') == 'repeat' and r['cognitive_state'] == state]
            if low_pitch_repeats:
                if len(low_pitch_repeats) != 1:
                    raise ValueError('Each state can have only one low-pitch repeat.')
                repeat = low_pitch_repeats[0]
                original = trials_by_index.get(int(repeat['repeat_of_trial_index']))
                if (not original or original['kind'] != 'estimate' or original['cognitive_state'] != state
                        or original['acoustic'] != 'pitch' or int(original['level_index']) != 0
                        or any(repeat[name] != original[name] for name in ('audio', 'reference_audio'))):
                    raise ValueError('Low-pitch repeat has an invalid original comparison.')
                first, second = [float(r['magnitude_estimate']) if truth(r.get('trial_completed')) else None
                                 for r in (original, repeat)]
                repeat_checks.append(dict(session=pid[0], participant=pid[1], state=state,
                                          original=first, repeat=second,
                                          difference=second-first if first is not None and second is not None else None))
                reference_ok[state] = True
                continue
            repeats = [r for r in records if r.get('kind') == 'reference_check' and r['cognitive_state'] == state]
            if len(repeats) > 1:
                raise ValueError('Each state can have only one reference repeat.')
            response = None
            if repeats and truth(repeats[0].get('trial_completed')):
                try:
                    value = float(repeats[0].get('magnitude_estimate'))
                    if math.isfinite(value) and value > 0:
                        response = value
                except (ValueError, TypeError):
                    pass
            reference_ok[state] = response == 100
            reference_checks.append(dict(session=pid[0], participant=pid[1], state=state,
                                         response=response, error=None if response is None else response - 100,
                                         outcome='missing' if response is None else 'pass' if reference_ok[state] else 'fail'))
        grouped = defaultdict(list)
        for r in records:
            if r.get('kind') == 'estimate':
                state = r['cognitive_state']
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
                reason = 'spoken attention failed or incomplete'
            elif require_attention and not reference_ok[trials[0]['cognitive_state']]:
                reason = 'state reference check failed or incomplete'
            elif len(trials)!=N_ESTIMATES or not all(truth(r.get('trial_completed')) for r in trials):
                reason = 'mapping incomplete (two completed endpoints required)'
            try:
                points = [(float(r['physical_value']), float(r['magnitude_estimate'])) for r in trials]
                refs = {float(r['reference_x']) for r in trials}
                if (len(refs)!=1 or any(not math.isfinite(v) or v<=0 for v in refs)
                        or any(not math.isfinite(x) or x<0 or not math.isfinite(y) or y<=0 for x,y in points)):
                    reason = reason or 'invalid physical values or nonpositive/nonfinite responses'
                if len({x for x,y in points}) != N_ESTIMATES:
                    reason = reason or 'duplicate or missing physical levels'
                reference_x = next(iter(refs))
                levels = {int(r['level_index']): float(r['physical_value']) for r in trials}
                if set(levels) != set(ENDPOINTS) or not levels[ENDPOINTS[0]] < reference_x < levels[ENDPOINTS[1]]:
                    reason = reason or 'invalid low/reference/high ordering'
            except (KeyError, ValueError, TypeError, StopIteration):
                reason = reason or 'invalid numeric metadata/response'
            if reason:
                exclusions.append(dict(session=pid[0], participant=pid[1], mapping_id=mapping_id, reason=reason))
                continue
            fit_points = points + ([(reference_x,100)] if include_reference else [])
            fitted = fit(fit_points, reference_x)
            entry = dict(session=pid[0], participant=pid[1], state_pair=pair_id, mapping_id=mapping_id,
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
        if entries and len({(e['reference_x'], tuple(sorted(x for x, _ in e['points']))) for e in entries}) != 1:
            raise ValueError('Stimulus levels or reference differ between participants within a mapping.')
        for polarity in ['positive','negative','none']:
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
        slopes = [e['m'] for e in entries if e['m'] is not None]
        summaries.append(dict(mapping_id=mapping_id, **mapping_metadata[mapping_id], N_assigned=len(assigned[mapping_id]), N=n,
            N_excluded=len(assigned[mapping_id])-n, N_positive=counts['positive'], N_negative=counts['negative'], N_none=counts['none'],
            polarity_proportion=prop, unanimity_all=unanimity_all, unanimity_pol=unanimity_pol,
            majority=majority, median_slope=float(np.median(slopes)) if slopes else None, groups=groups))
    cohort = next(iter(cohorts))
    return dict(data_type='MOCK' if cohort[1] else 'DEMO' if cohort[2] else 'REAL', manifest_hash=cohort[0],
        design_version=DESIGN_VERSION,
        state_counts={state:state_counts[state] for state in DIMENSIONS},
        pair_counts={pair:pair_counts[pair] for pair in pair_lookup},
        participants=len(participants), trials=len(unique), duplicates_removed=duplicate_count,
        include_reference=include_reference, require_attention=require_attention, individual=individual,
        exclusions=exclusions, mappings=summaries, reference_checks=reference_checks, repeat_checks=repeat_checks,
        notes=['Two observed endpoints per mapping. The assigned reference is used only in the optional sensitivity fit.',
               'Two cognitive states per participant; all five acoustic characteristics for each.',
               'Direction is descriptive: the sign of the high-versus-low response contrast.',
               'Two observations give no residual degrees of freedom for an individual fit.',
               'A zero physical endpoint supports direction and response contrast but has no log-log slope.',
               'Default quality filters require the scheduled spoken checks. Questionnaire attention responses are exported for review. Earlier sessions with identical reference checks also require a rating of 100 for the relevant state.',
               'Low-pitch repeats are reported separately and do not determine analysis eligibility.',
               'N uses complete, quality-eligible participant mappings; N_assigned and exclusions reported separately.',
               'Client playback starts and response times are descriptive, not proof of listening.'])


def write_outputs(result, directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    (directory/'analysis.json').write_text(json.dumps(result, indent=2, allow_nan=False), encoding='utf-8')
    for filename, records in [('individual-fits.csv', [{k:v for k,v in r.items() if k!='points'} for r in result['individual']]),
                              ('mapping-summary.csv', [{k:v for k,v in r.items() if k!='groups'} for r in result['mappings']]),
                              ('exclusions.csv', result['exclusions']),
                              ('reference-checks.csv', result['reference_checks']),
                              ('low-pitch-repeats.csv', result['repeat_checks']),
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
