"""Run EDIAAS on Streamlit Community Cloud with a disposable local database."""
import gzip
import os
from pathlib import Path
import runpy
import subprocess
import tempfile

import psycopg
import streamlit as st

ROOT = Path(__file__).resolve().parent
TABLES = ('dim_survey_year dim_country dim_education dim_employment dim_org_size '
          'dim_role dim_technology dim_ai_tool respondent ai_sentiment '
          'respondent_role respondent_ai_tool respondent_technology').split()


@st.cache_resource(show_spinner='Preparing the four-year survey database…')
def prepare_database():
    directory = Path(tempfile.mkdtemp(prefix='ediaas-'))
    bindir = Path(subprocess.check_output(['pg_config', '--bindir'], text=True).strip())
    data = directory / 'cluster'
    env = dict(os.environ, PGHOST=str(directory), PGPORT='55432', PGUSER='ediaas')
    def pg(name, *args):
        subprocess.run([str(bindir / name), *args], env=env, check=True)
    pg('initdb', '-D', str(data), '-A', 'trust', '-U', 'ediaas', '--locale=C', '-E', 'UTF8')
    pg('pg_ctl', '-D', str(data), '-l', str(directory / 'postgres.log'), '-o',
       f"-k {directory} -p 55432 -c listen_addresses='' -c max_parallel_workers_per_gather=0", 'start')
    try:
        pg('createdb', 'cse460_ediaas')
        dsn = f"dbname=cse460_ediaas host={directory} port=55432 user=ediaas"
        with psycopg.connect(dsn) as conn:
            conn.execute((ROOT/'schema.sql').read_text())
            for name in TABLES:
                with gzip.open(ROOT/'data'/f'{name}.csv.gz', 'rb') as source:
                    columns = source.readline().decode('utf-8-sig').strip().split(',')
                    if not all(column.isidentifier() for column in columns):
                        raise ValueError(f'Unexpected column in {name}')
                    with conn.cursor().copy(f"COPY {name} ({', '.join(columns)}) FROM STDIN WITH (FORMAT CSV)") as writer:
                        while chunk := source.read(1024 * 1024):
                            writer.write(chunk)
            conn.execute((ROOT/'trigger.sql').read_text())
            conn.execute('ANALYZE')
        return dsn
    except BaseException:
        pg('pg_ctl', '-D', str(data), '-m', 'fast', 'stop')
        raise


os.environ['EDIAAS_DSN'] = prepare_database()
runpy.run_path(str(ROOT/'dashboard.py'), run_name='__main__')
