"""Exercise all 15 pairs in isolated workspaces; never reset collection data."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from settings import SESSION_CONFIGS
from design import comparison_count, load_manifest
from analysis import analyze, read_csv


def main():
    output = ROOT / 'outputs' / 'reference-check-bots'
    demo_manifest = os.environ.get('MAPPING_DEMO_MANIFEST')
    manifest = load_manifest(demo_manifest)
    n_rounds = comparison_count(manifest) + len(manifest['attention_checks'])
    output.mkdir(parents=True, exist_ok=True)
    cli = [sys.executable, '-c', 'from otree.main import execute_from_command_line; execute_from_command_line()']
    for config in (config for config in SESSION_CONFIGS if not config.get('balanced')):
        with tempfile.TemporaryDirectory(prefix='bot-workspace-', dir=output) as temporary:
            workspace = Path(temporary).resolve()
            assert workspace.is_relative_to(output.resolve())
            names = ['settings.py', 'design.py', 'stimuli.json', 'onboarding', 'mapping', 'debrief', '_templates', '_static']
            if demo_manifest and demo_manifest not in names:
                names.append(demo_manifest)
            for name in names:
                source = ROOT / name
                if source.is_dir():
                    shutil.copytree(source, workspace / name, ignore=shutil.ignore_patterns('__pycache__'))
                else:
                    shutil.copy2(source, workspace / name)
            export_dir = output / config['name']
            run = subprocess.run([*cli, 'test', config['name'], '2', '--export', str(export_dir)],
                cwd=workspace, env=dict(os.environ, OTREE_IN_MEMORY='1', MAPPING_DEMO_AUDIO='1'),
                capture_output=True, text=True, encoding='utf-8', errors='replace')
            (output / f"{config['name']}.log").write_text(run.stdout + run.stderr, encoding='utf-8')
            if run.returncode:
                raise RuntimeError(f"{config['name']} failed; see its log.\n{(run.stdout+run.stderr)[-2000:]}")
            results = []
            for filename in ['mapping_custom.csv', 'mapping.csv', 'all_apps_wide.csv']:
                rows = read_csv((export_dir / filename).read_text(encoding='utf-8-sig'))
                result = analyze(rows)
                assert result['participants'] == 2
                assert result['trials'] == 2 * n_rounds
                assert len(result['individual']) == 20
                assert not result['exclusions']
                if demo_manifest:
                    assert len(result['reference_checks']) + len(result['repeat_checks']) == 4
                else:
                    assert len(result['repeat_checks']) == 4
                    assert all(check['original'] == check['repeat'] for check in result['repeat_checks'])
                pair = config['cognitive_states']
                assert result['pair_counts']['__'.join(pair)] == 2
                assert all(result['state_counts'][state] == 2 for state in pair)
                first_states = {r['participant_code']: r['cognitive_state'] for r in rows if int(r['trial_index']) == 1}
                assert sorted(first_states.values()) == sorted(pair)
                results.append(sorted((r['participant'], r['mapping_id'], r['m']) for r in result['individual']))
            assert results[0] == results[1] == results[2]
            print(f"PASS {' + '.join(pair)}: 2 participants, {2 * n_rounds} trials, 20 fits; exports agree", flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
