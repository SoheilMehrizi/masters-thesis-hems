"""Load mounted Compose secrets and launch one platform service."""

import os
from pathlib import Path
import sys

from psycopg.conninfo import make_conninfo


def secret(name):
    return (Path('/run/secrets') / name).read_text(encoding='utf-8-sig').rstrip('\r\n')


def main(service):
    runtime_password = secret('runtime_password')
    if service == 'provision':
        from .provision import main as provision

        os.environ['HEMS_PLATFORM_ADMIN_DSN'] = make_conninfo(
            host='database', dbname='hems', user='postgres', password=secret('database_password'))
        os.environ['HEMS_PLATFORM_RUNTIME_PASSWORD'] = runtime_password
        provision()
        return
    os.environ['HEMS_PLATFORM_DSN'] = make_conninfo(
        host='database', dbname='hems', user='hems_runtime_worker', password=runtime_password)
    if service == 'worker':
        from .worker import main as work

        work()
    elif service == 'worker-health':
        from .queue import PostgresQueue

        PostgresQueue(os.environ['HEMS_PLATFORM_DSN']).ready()
        if not Path('/app/data/recovered/PACKAGE_MANIFEST.json').is_file():
            raise RuntimeError('Missing recovered simulator artifacts')
    elif service == 'api':
        from uvicorn import run

        os.environ['HEMS_PLATFORM_TOKEN'] = secret('access_token')
        run('hems_sim.platform.api:configured_app', factory=True, host='0.0.0.0', port=8510)
    else:
        raise ValueError('Unknown platform service')


if __name__ == '__main__':
    main(sys.argv[1])
