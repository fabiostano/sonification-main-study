from os import environ
from design import DIMENSIONS

SESSION_CONFIGS = [
    dict(name=('mapping_demo' if state == 'focus' else f'mapping_demo_{state}') if demo else f'mapping_{state}',
         display_name=f'{order}. {label} — {"DEMO audio" if demo else "collection"}',
         num_demo_participants=2 if demo else 1,
         app_sequence=['onboarding', 'mapping', 'debrief'], demo=demo, cognitive_state=state)
    for demo in (True, False)
    for order, (state, (label, _)) in enumerate(DIMENSIONS.items(), 1)
]
SESSION_CONFIG_DEFAULTS = dict(real_world_currency_per_point=0, participation_fee=0, doc='')
PARTICIPANT_FIELDS = ['schedule', 'profile', 'finished']
SESSION_FIELDS = ['manifest', 'manifest_hash']
LANGUAGE_CODE = 'en'
REAL_WORLD_CURRENCY_CODE = 'EUR'
USE_POINTS = False
ADMIN_USERNAME = 'admin'
ADMIN_PASSWORD = environ.get('OTREE_ADMIN_PASSWORD')
SECRET_KEY = environ.get('OTREE_SECRET_KEY', 'main-study-development-only-change-for-hosting')
INSTALLED_APPS = ['otree']
