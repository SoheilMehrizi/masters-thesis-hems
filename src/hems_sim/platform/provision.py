"""Apply the local migration and grant a dedicated runtime database role."""

import os

from psycopg import connect, sql

from .queue import PostgresQueue


def main():
    dsn = os.environ['HEMS_PLATFORM_ADMIN_DSN']
    password = os.environ['HEMS_PLATFORM_RUNTIME_PASSWORD']
    if len(password) < 24:
        raise ValueError('Set a strong runtime database password')
    PostgresQueue(dsn).migrate()
    with connect(dsn) as db:
        db.execute('SELECT pg_advisory_xact_lock(73002)')
        if db.execute("SELECT 1 FROM pg_roles WHERE rolname='hems_runtime_worker'").fetchone():
            db.execute(sql.SQL('ALTER ROLE hems_runtime_worker PASSWORD {}').format(sql.Literal(password)))
        else:
            db.execute(sql.SQL('CREATE ROLE hems_runtime_worker LOGIN PASSWORD {}').format(sql.Literal(password)))
        db.execute('GRANT USAGE ON SCHEMA hems_runtime TO hems_runtime_worker')
        db.execute('GRANT SELECT, INSERT, UPDATE ON hems_runtime.runs TO hems_runtime_worker')


if __name__ == '__main__':
    main()
