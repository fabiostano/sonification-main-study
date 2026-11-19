"""Exercise all cohorts in isolated workspaces; never reset collection data."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from settings import SESSION_CONFIGS
from analysis import analyze, read_csv


def main():
    output = ROOT / 'outputs' / 'five-level-bots'
    output.mkdir(parents=True, exist_ok=True)
    executable = Path(sys.executable).parent / 'otree.exe'
    for config in SESSION_CONFIGS:
        if not config['demo']:
            continue
        with tempfile.TemporaryDirectory(prefix='bot-workspace-', dir=output) as temporary:
            workspace = Path(temporary).resolve()
            assert workspace.is_relative_to(output.resolve())
            for name in ['settings.py', 'design.py', 'stimuli.json', 'onboarding', 'mapping', 'debrief', '_templates', '_static']:
                source = ROOT / name
                if source.is_dir():
                    shutil.copytree(source, workspace / name, ignore=shutil.ignore_patterns('__pycache__'))
                else:
                    shutil.copy2(source, workspace / name)
            export_dir = output / config['name']
            run = subprocess.run([str(executable), 'test', config['name'], '2', '--export', str(export_dir)],
                cwd=workspace, env=dict(os.environ, OTREE_IN_MEMORY='1'), capture_output=True, text=True)
            (output / f"{config['name']}.log").write_text(run.stdout + run.stderr, encoding='utf-8')
            if run.returncode:
                raise RuntimeError(f"{config['name']} failed; see its log.\n{(run.stdout+run.stderr)[-2000:]}")
            results = []
            for filename in ['mapping_custom.csv', 'mapping.csv', 'all_apps_wide.csv']:
                result = analyze(read_csv((export_dir / filename).read_text(encoding='utf-8-sig')))
                assert result['participants'] == 2
                assert result['trials'] == 44
                assert len(result['individual']) == 10
                assert not result['exclusions']
                assert result['state_counts'][config['cognitive_state']] == 2
                results.append(sorted((r['participant'], r['mapping_id'], r['m']) for r in result['individual']))
            assert results[0] == results[1] == results[2]
            print(f"PASS {config['cognitive_state']}: 2 participants, 44 trials, 10 fits; custom/app/wide exports agree", flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
