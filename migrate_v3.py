"""Add v3 fields to an existing oTree PostgreSQL database."""

from contextlib import closing
from os import environ


ADD_V3_RATINGS = """
ALTER TABLE IF EXISTS mapping_player
    ADD COLUMN IF NOT EXISTS bodily_salience integer,
    ADD COLUMN IF NOT EXISTS mental_salience integer,
    ADD COLUMN IF NOT EXISTS valence integer,
    ADD COLUMN IF NOT EXISTS controllability integer,
    ADD COLUMN IF NOT EXISTS arousal integer,
    ADD COLUMN IF NOT EXISTS desired_intensity integer,
    ADD COLUMN IF NOT EXISTS usefulness integer,
    ADD COLUMN IF NOT EXISTS questionnaire_attention_answer integer
"""

ADD_PROLIFIC_ID = """
ALTER TABLE IF EXISTS onboarding_player ADD COLUMN IF NOT EXISTS prolific_id varchar(64)
"""


def main():
    database_url = environ.get('DATABASE_URL')
    if not database_url:
        print('No DATABASE_URL configured. Skipping the PostgreSQL migration.')
        return

    import psycopg2

    with closing(psycopg2.connect(database_url, connect_timeout=10)) as connection, connection, connection.cursor() as cursor:
        cursor.execute("SET LOCAL lock_timeout = '10s'")
        # A fresh database gets the full schema when oTree starts.
        cursor.execute(ADD_V3_RATINGS)
        cursor.execute(ADD_PROLIFIC_ID)

    print('Checked PostgreSQL schema for v3 ratings and Prolific IDs.')


if __name__ == '__main__':
    main()
