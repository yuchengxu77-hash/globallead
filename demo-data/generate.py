"""Generate 100,000 fictional companies using only Python's standard library."""
from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import tempfile

COUNT = 100_000
COUNTRIES = ('US', 'DE', 'GB', 'FR', 'IT', 'CA', 'AU', 'JP', 'KR', 'BR', 'MX', 'NL')
SECTORS = (
    ('Industrial machinery', 'Industrial valve'),
    ('Automotive components', 'Seat frame'),
    ('Electrical equipment', 'Electric motor'),
    ('Building materials', 'Ceramic tile'),
    ('Packaging', 'Corrugated carton'),
    ('Textiles', 'Cotton fabric'),
    ('Renewable energy', 'Solar mounting bracket'),
    ('Food processing equipment', 'Conveyor belt'),
    ('Agricultural equipment', 'Irrigation pump'),
    ('Tools and hardware', 'Precision bearing'),
)


def record(index: int) -> tuple:
    industry, product = SECTORS[(index - 1) % len(SECTORS)]
    country = COUNTRIES[((index - 1) // len(SECTORS)) % len(COUNTRIES)]
    return (index, f'synthetic-demo-{index:06d}',
            f'SYNTHETIC DEMO Company {index:06d}', country, industry, product,
            f'company-{index:06d}.example', 'synthetic_demo', 1, 'unverified', 0, 0)


def main() -> None:
    output = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix='globallead-synthetic-') as temporary:
        database = Path(temporary) / 'globallead-demo.sqlite3'
        with sqlite3.connect(database) as connection:
            connection.executescript('''
                CREATE TABLE companies (
                    id INTEGER PRIMARY KEY,
                    company_id TEXT NOT NULL UNIQUE,
                    name TEXT NOT NULL,
                    country TEXT NOT NULL,
                    industry TEXT NOT NULL,
                    product TEXT NOT NULL,
                    domain TEXT NOT NULL UNIQUE,
                    source_tag TEXT NOT NULL CHECK(source_tag='synthetic_demo'),
                    is_synthetic INTEGER NOT NULL CHECK(is_synthetic=1),
                    identity_status TEXT NOT NULL CHECK(identity_status='unverified'),
                    ai_allowed INTEGER NOT NULL CHECK(ai_allowed=0),
                    crm_write INTEGER NOT NULL CHECK(crm_write=0)
                );
                CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            ''')
            connection.executemany('INSERT INTO companies VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',
                                   (record(i) for i in range(1, COUNT + 1)))
            connection.executemany('INSERT INTO metadata VALUES (?,?)', [
                ('dataset', 'GlobalLead AI synthetic demo'),
                ('schema_version', '1'), ('record_count', str(COUNT)),
                ('source', 'Algorithmically generated; no external or production data'),
                ('purpose', 'UI demonstrations and local testing only'),
                ('real_contacts', 'none'),
            ])
            connection.executescript('CREATE INDEX companies_country ON companies(country); '
                                     'CREATE INDEX companies_industry ON companies(industry); '
                                     'CREATE INDEX companies_name ON companies(name);')
            assert connection.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
            assert connection.execute('SELECT COUNT(*) FROM companies').fetchone()[0] == COUNT
            assert connection.execute('SELECT COUNT(DISTINCT domain) FROM companies').fetchone()[0] == COUNT
            assert connection.execute("SELECT COUNT(*) FROM companies WHERE domain NOT LIKE '%.example' OR is_synthetic != 1 OR ai_allowed != 0 OR crm_write != 0").fetchone()[0] == 0
            country_counts = dict(connection.execute('SELECT country,COUNT(*) FROM companies GROUP BY country'))
            industry_counts = dict(connection.execute('SELECT industry,COUNT(*) FROM companies GROUP BY industry'))
            connection.commit()
        connection.close()
        archive = output / 'globallead-demo.sqlite3.gz'
        with database.open('rb') as source, archive.open('wb') as destination:
            with gzip.GzipFile(filename='', mode='wb', fileobj=destination, mtime=0) as compressed:
                shutil.copyfileobj(source, compressed)
        # Verify the distributed bytes decompress back to the exact database.
        with gzip.open(archive, 'rb') as compressed:
            decompressed_digest = hashlib.file_digest(compressed, 'sha256').hexdigest()
        with database.open('rb') as source:
            digest = hashlib.file_digest(source, 'sha256').hexdigest()
        assert digest == decompressed_digest
        manifest = {
            'record_count': COUNT, 'synthetic': True, 'source': 'generated_only',
            'contains_real_company_data': False, 'contains_personal_contacts': False,
            'contains_credentials': False, 'reserved_domain_suffix': '.example',
            'integrity_check': 'ok', 'distinct_domains': COUNT,
            'sqlite_sha256': digest, 'archive_sha256': hashlib.sha256(archive.read_bytes()).hexdigest(),
            'sqlite_bytes': database.stat().st_size, 'archive_bytes': archive.stat().st_size,
            'countries': country_counts, 'industries': industry_counts,
        }
        (output / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
        columns = ('id','company_id','name','country','industry','product','domain','source_tag',
                   'is_synthetic','identity_status','ai_allowed','crm_write')
        preview = [dict(zip(columns, record(i))) for i in range(1, 6)]
        (output / 'preview.json').write_text(json.dumps(preview, indent=2) + '\n', encoding='utf-8')
        print(json.dumps(manifest, indent=2))


if __name__ == '__main__':
    main()
