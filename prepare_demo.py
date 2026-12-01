"""Create provisional, deterministic demo audio. Never overwrite approved stimuli."""
import argparse
import hashlib
import json
import subprocess
import wave
import numpy as np
from design import ROOT, ACOUSTICS, REFERENCE_INDEX, N_LEVELS


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--force', action='store_true', help='Replace existing draft demo manifest')
    args = parser.parse_args()
    target = ROOT / 'stimuli.json'
    if target.exists():
        existing = json.loads(target.read_text())
        if existing.get('status') == 'approved' or not args.force:
            raise SystemExit('Manifest exists. Approved stimuli are never overwritten; use --force for draft demo only.')
    folder = ROOT / '_static' / 'audio'
    folder.mkdir(parents=True, exist_ok=True)
    sr = 24000
    t = np.arange(sr * 8) / sr
    noise = np.random.default_rng(20261117).standard_normal(len(t))
    noise /= np.sqrt(np.mean(noise ** 2))
    baseline = dict(pitch=220, brightness=.3, roughness=.18, noisiness=.06, pulse_frequency=2)
    steps = dict(pitch=1.09, brightness=1.22, roughness=1.25, noisiness=1.3, pulse_frequency=1.23)
    definitions = dict(pitch=('Hz', 'Harmonic fundamental frequency'),
        brightness=('ratio', 'Adjacent harmonic amplitude ratio; higher means more upper-harmonic energy'),
        roughness=('ratio', '70 Hz amplitude modulation depth'),
        noisiness=('ratio', 'Added noise RMS divided by modulated tonal RMS'),
        pulse_frequency=('Hz', 'Slow amplitude modulation rate at depth 0.25'))
    def write(name, params):
        signal = sum(params['brightness'] ** k * np.sin(2*np.pi*(k+1)*params['pitch']*t + k*.7) for k in range(8))
        signal *= (1 + params['roughness']*np.sin(2*np.pi*70*t)) * (1 + .25*np.sin(2*np.pi*params['pulse_frequency']*t))
        signal /= np.sqrt(np.mean(signal**2))
        signal += params['noisiness'] * noise
        signal *= .09 / np.sqrt(np.mean(signal**2))
        ramp = np.sin(np.linspace(0, np.pi/2, sr//2))**2
        signal[:len(ramp)] *= ramp
        signal[-len(ramp):] *= ramp[::-1]
        if np.max(np.abs(signal)) >= 1:
            raise ValueError('Clipping')
        path = folder / f'{name}.wav'
        with wave.open(str(path), 'wb') as f:
            f.setnchannels(1); f.setsampwidth(2); f.setframerate(sr)
            f.writeframes(np.round(signal*32767).astype('<i2').tobytes())
        return dict(audio=f'audio/{name}.wav', sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    reference = write('reference', baseline)
    manifest = dict(version='demo-3-five-level-en', status='draft', base_id='DEMO_harmonic_carrier', duration_s=8, axes={}, attention_checks=[])
    for acoustic in ACOUSTICS:
        levels = []
        for i in range(N_LEVELS):
            params = dict(baseline)
            params[acoustic] *= steps[acoustic] ** (2 * (i - REFERENCE_INDEX))
            asset = reference if i == REFERENCE_INDEX else write(f'five_{acoustic}_{i}', params)
            levels.append(dict(stimulus_id=f'five_{acoustic}_{i}', physical_value=params[acoustic], **asset))
        unit, definition = definitions[acoustic]
        manifest['axes'][acoustic] = dict(reference_index=REFERENCE_INDEX, unit=unit, parameter_definition=definition, levels=levels)
    # Separate spoken clips, never part of the manipulated experimental series.
    for i, answer in enumerate(['river', 'garden'], 1):
        path = folder / f'check-en-zira-{i}.wav'
        safe_path = str(path).replace("'", "''")
        command = ("$ErrorActionPreference = 'Stop'; Add-Type -AssemblyName System.Speech; "
                   "$speaker = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                   "$speaker.SelectVoice('Microsoft Zira Desktop'); "
                   "if ($speaker.Voice.Culture.Name -ne 'en-US') { throw 'Install the US-English Zira voice' }; "
                   "$speaker.Rate=-2; "
                   f"$speaker.SetOutputToWaveFile('{safe_path}'); "
                   f"$speaker.Speak('Please type the word {answer} in the answer box.'); $speaker.Dispose()")
        if not path.is_file():
            subprocess.run(['powershell.exe', '-NoProfile', '-Command', command], check=True)
        if not path.is_file():
            raise RuntimeError('Spoken checks require Windows System.Speech, or supply recorded check WAVs.')
        manifest['attention_checks'].append(dict(audio=f'audio/check_{i}.wav', answer=answer,
            sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    target.write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    print('Created draft demo manifest and audio. Production collection remains blocked.')


if __name__ == '__main__':
    main()
