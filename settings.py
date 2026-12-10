from os import environ
from design import DIMENSIONS, STATE_PAIRS

DEMO_AUDIO = environ.get('MAPPING_DEMO_AUDIO') == '1'

SESSION_CONFIGS = [
    dict(name=f'mapping_{first}__{second}',
         display_name=f'{order:02}. {DIMENSIONS[first][0]} + {DIMENSIONS[second][0]}',
         num_demo_participants=2,
         app_sequence=['onboarding', 'mapping', 'debrief'], demo=DEMO_AUDIO,
         cognitive_states=[first, second])
    for order, (first, second) in enumerate(STATE_PAIRS, 1)
]
SESSION_CONFIGS.append(dict(
    name='mapping_balanced', display_name='Balanced study · three state pairs',
    num_demo_participants=6, app_sequence=['onboarding', 'mapping', 'debrief'], demo=DEMO_AUDIO,
    balanced=True, balanced_state_pairs=environ.get(
        'MAPPING_BALANCED_STATE_PAIRS', 'focus+workload,focus+relaxation,workload+relaxation'),
))
SESSION_CONFIG_DEFAULTS = dict(real_world_currency_per_point=0, participation_fee=0, doc='',
                               prolific_completion_code=environ.get('MAPPING_PROLIFIC_COMPLETION_CODE', ''),
                               prolific_equipment_code=environ.get('MAPPING_PROLIFIC_EQUIPMENT_CODE', ''),
                               prolific_incompatible_device_code=environ.get('MAPPING_PROLIFIC_INCOMPATIBLE_DEVICE_CODE', ''),
                               prolific_declined_code=environ.get('MAPPING_PROLIFIC_DECLINED_CODE', ''))
PARTICIPANT_FIELDS = ['schedule', 'profile', 'finished', 'assigned_state_order']
SESSION_FIELDS = ['manifest', 'manifest_hash']
LANGUAGE_CODE = 'en'
REAL_WORLD_CURRENCY_CODE = 'EUR'
USE_POINTS = False
ADMIN_USERNAME = 'admin'
ADMIN_PASSWORD = environ.get('OTREE_ADMIN_PASSWORD')
SECRET_KEY = environ.get('OTREE_SECRET_KEY', 'main-study-development-only-change-for-hosting')
INSTALLED_APPS = ['otree']
