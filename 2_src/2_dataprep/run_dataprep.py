"""DataPrep orchestrator V1: two isolated runs, fail-fast, SHA-256 reproducibility.
Run from PyCharm or: python 2_src/2_dataprep/run_dataprep.py
Only a successful validation marker authorizes downstream imports.
"""
import csv
import hashlib
import importlib.metadata
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from datetime import datetime

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR.parent))
from common.config import (DATA_DIR, INTERMEDIATE_DIR, PROCESSED_DIR,
                           REJECTED_DIR, DATAPREP_DIR, AUDIT_DIR, FILES, ENCODING)

STEPS = (
    ('00_encoding_check.py', 'encoding_check.csv'),
    ('01_structural_repair.py', 'structural_summary.csv'),
    ('02_normalization.py', 'normalization_summary.csv'),
    ('03_clean_books.py', 'books_quality_checks.csv'),
    ('04_clean_users.py', 'users_quality_checks.csv'),
    ('05_clean_ratings.py', 'ratings_quality_checks.csv'),
    ('06_clean_themes.py', 'themes_quality_checks.csv'),
    ('07_referential_integrity.py', 'integrity_checks.csv'),
    ('08_quality_checks.py', 'quality_checks.csv'),
)
OUTPUTS = {'books_clean.csv', 'users_clean.csv', 'ratings_clean.csv',
           'ratings_implicit.csv', 'ratings_explicit.csv', 'book_enrichment.csv',
           'book_categories.csv', 'book_themes.csv'}
AUDIT_REFERENCE = '20261202_210702_178594'
FOLDERS = ('intermediate', 'processed', 'rejected')

# Each child sees the same raw sources but only its own working directories.
# Patch configuration before importing the unchanged validated stage module.
LAUNCHER = r'''
import sys, runpy
from pathlib import Path
script, work, report, audit = map(Path, sys.argv[1:5])
sys.path.insert(0, str(script.parent.parent))
import common.config as config
config.INTERMEDIATE_DIR = work / 'intermediate'
config.PROCESSED_DIR = work / 'processed'
config.REJECTED_DIR = work / 'rejected'
config.DATAPREP_DIR = report
if script.name.startswith('00_'):
    runpy.run_path(str(script), run_name='__main__')
else:
    module = runpy.run_path(str(script), run_name='dataprep_stage')
    if script.name.startswith('08_'):
        module['run'](output_dir=report, report_dirs=[report], audit_dir=audit)
    else:
        module['run'](output_dir=report)
'''


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def manifest(folder):
    return {p.relative_to(folder).as_posix(): digest(p)
            for p in sorted(folder.rglob('*')) if p.is_file()}


def write_csv(path, fields, records):
    with path.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.writer(stream, delimiter=';')
        writer.writerow(fields)
        writer.writerows(records)


def atomic_text(path, value):
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(value, encoding='utf-8')
    temp.replace(path)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def read_csv(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream, delimiter=';'))


def verify_quality(report):
    rows = read_csv(report / 'quality_checks.csv')
    checks = {r['check']: r for r in rows}
    expected = {f'CQ{i:02d}' for i in range(1, 15)} | {
        'INTEGRITY_GATE', 'REPORT_INPUT_HASHES', 'IR08', 'IR09', 'IR10',
        'YEAR_RECONCILIATION', 'NORMALIZATION_HASHES', 'CONFLICT_TRACE',
        'THEME_CONFLICT_TRACE', 'REPORT_READ_ONLY', 'READ_ONLY'}
    require(len(rows) == len(checks), 'Duplicate quality check identifiers')
    require(expected <= checks.keys(), 'Missing required blocking quality checks')
    require(all(checks[k]['severity'] == 'blocking' and checks[k]['status'] == 'PASS'
                for k in expected), 'Required quality check failed')
    require(all(r['status'] == 'PASS' for r in rows if r['severity'] == 'blocking'),
            'Unexpected blocking quality failure')
    require(all(checks.get(f'CQ{i:02d}', {}).get('status') == 'INFO' for i in range(15, 27)),
            'Missing vigilance indicators')


def execute_pass(work, report, audit, results, root, label):
    for folder in FOLDERS:
        (work / folder).mkdir(parents=True, exist_ok=False)
    report.mkdir(parents=True, exist_ok=False)
    logs = report / 'logs'
    logs.mkdir()
    for name, required_report in STEPS:
        start = time.perf_counter()
        code = -1
        status = 'FAIL'
        log = logs / (Path(name).stem + '.txt')
        print(f'{label} | {name}', flush=True)
        try:
            env = os.environ.copy()
            env['PYTHONHASHSEED'] = '0'
            with log.open('w', encoding='utf-8') as stream:
                process = subprocess.run(
                    [sys.executable, '-X', 'utf8', '-u', '-c', LAUNCHER,
                     str(SCRIPT_DIR / name), str(work), str(report), str(audit)],
                    cwd=SCRIPT_DIR, stdout=stream, stderr=subprocess.STDOUT, env=env)
            code = process.returncode
            require(code == 0, f'{name}: exit code {code}; see {log}')
            if name.startswith('00_'):
                candidates = list(report.glob('*/encoding_check.csv'))
                require(len(candidates) == 1, 'Encoding report missing or ambiguous')
                for filename in ('encoding_check.csv', 'encoding_check.txt'):
                    (candidates[0].parent / filename).replace(report / filename)
                candidates[0].parent.rmdir()
                entries = read_csv(report / required_report)
                utf8 = [r for r in entries if r['encoding'] == 'utf-8']
                require(len(utf8) == len(FILES) and {r['file'] for r in utf8} == set(FILES)
                        and all(r['strict_ok'] == 'True' for r in utf8), 'Strict UTF-8 check failed')
            target = report / required_report
            require(target.is_file() and target.stat().st_size > 0,
                    f'Missing or empty report: {target}')
            if name.startswith('08_'):
                verify_quality(report)
            status = 'PASS'
        finally:
            results.append((label, name, status, code, round(time.perf_counter()-start, 3),
                            str(log.relative_to(root))))
            save_status(root, results)
            print(f'  {status}', flush=True)
    require(set(p.name for p in (work/'processed').iterdir()) == OUTPUTS,
            'Unexpected processed file set')
    return {folder: manifest(work / folder) for folder in FOLDERS}


def save_status(root, results):
    write_csv(root/'execution_status.csv',
              ['pass','script','status','return_code','seconds','log'], results)


def publish(work, destinations, expected, raw_check, marker, run_id):
    # Prepare copies on the destination filesystem. Keep old directories as
    # backups until all swaps, hash checks and the validation marker succeed.
    prepared, backups, installed = {}, {}, []
    try:
        for folder, destination in destinations.items():
            stage = destination.with_name(destination.name + '.new_' + run_id)
            backup = destination.with_name(destination.name + '.backup_' + run_id)
            require(not stage.exists() and not backup.exists(), 'Publication path already exists')
            require(not destination.is_symlink(), 'Refusing symbolic-link destination')
            prepared[folder] = stage
            shutil.copytree(work/folder, stage)
            require(manifest(stage) == expected[folder], f'Copy verification failed: {folder}')
        for folder, destination in destinations.items():
            if destination.exists():
                backup = destination.with_name(destination.name + '.backup_' + run_id)
                destination.rename(backup)
                backups[folder] = backup
            prepared[folder].rename(destination)
            installed.append(folder)
        for folder, destination in destinations.items():
            require(manifest(destination) == expected[folder], f'Publication verification failed: {folder}')
        raw_check()
        atomic_text(marker, 'PASS\nrun_id=' + run_id + '\n' + '\n'.join(
            f'{key}={value}' for key, value in sorted(expected['processed'].items())) + '\n')
    except BaseException:
        marker.unlink(missing_ok=True)
        for folder in reversed(installed):
            destinations[folder].rename(prepared[folder])
        for folder, backup in backups.items():
            backup.rename(destinations[folder])
        raise
    finally:
        for stage in prepared.values():
            if stage.exists():
                shutil.rmtree(stage)
    for backup in backups.values():
        try:
            shutil.rmtree(backup)
        except OSError as exc:
            print(f'Warning: backup retained at {backup}: {exc}')


def run():
    DATAPREP_DIR.mkdir(parents=True, exist_ok=True)
    data_root = DATA_DIR.parent
    lock = data_root / '.dataprep.lock'
    marker = data_root / 'DATAPREP_VALIDATED.txt'
    try:
        with lock.open('x', encoding='utf-8') as stream:
            stream.write(str(os.getpid()))
    except FileExistsError:
        print(f'Another run or stale lock exists: {lock}. Check before removing it.')
        return 1
    run_id = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    root = DATAPREP_DIR / run_id
    work_root = data_root / '.dataprep_runs' / run_id
    results = []
    status = 'FAIL'
    error = ''
    start = time.perf_counter()
    try:
        marker.unlink(missing_ok=True)
        root.mkdir(exist_ok=False)
        require(ENCODING == 'utf-8', 'Configuration must use UTF-8')
        require(all((DATA_DIR/n).is_file() for n in FILES), 'Missing raw sources')
        require(all((SCRIPT_DIR/n).is_file() for n, _ in STEPS), 'Missing DataPrep scripts')
        audit_source = AUDIT_DIR / AUDIT_REFERENCE / 'inventory.csv'
        require(audit_source.is_file(), f'Missing reference inventory: {audit_source}')
        audit = root / 'audit_reference'
        audit.mkdir()
        shutil.copy2(audit_source, audit/'inventory.csv')
        audit_hash = digest(audit_source)
        require(digest(audit/'inventory.csv') == audit_hash, 'Audit copy differs')
        raw_before = {n: digest(DATA_DIR/n) for n in FILES}
        sources = [SCRIPT_DIR/n for n, _ in STEPS] + [Path(__file__), SCRIPT_DIR.parent/'common'/'config.py']
        code_before = {p: digest(p) for p in sources}
        versions = {n: importlib.metadata.version(n) for n in ('ftfy','langdetect')}
        require(versions == {'ftfy':'6.3.1','langdetect':'1.0.9'}, f'Unexpected dependency versions: {versions}')
        write_csv(root/'environment.csv',['component','version'], [('python',sys.version), *versions.items()])
        write_csv(root/'code_hashes.csv',['file','sha256'], [(p.name,h) for p,h in code_before.items()])
        def raw_check():
            require(raw_before == {n:digest(DATA_DIR/n) for n in FILES}, 'Raw sources changed')
            require(all(digest(p)==h for p,h in code_before.items()), 'Script/config changed during execution')
            require(digest(audit_source)==audit_hash==digest(audit/'inventory.csv'), 'Audit reference changed')
        first = execute_pass(work_root/'pass_1', root/'pass_1', audit, results, root, 'pass_1')
        raw_check()
        second = execute_pass(work_root/'pass_2', root/'pass_2', audit, results, root, 'pass_2')
        raw_check()
        comparison = []
        for folder in FOLDERS:
            for name in sorted(first[folder].keys() | second[folder].keys()):
                a,b = first[folder].get(name,''),second[folder].get(name,'')
                comparison.append((folder,name,a,b,'PASS' if a and a==b else 'FAIL'))
        write_csv(root/'reproducibility.csv',['folder','file','sha256_pass_1','sha256_pass_2','status'],comparison)
        require(first == second, 'Output reproducibility failed; see reproducibility.csv')
        # Compare stable analytical reports, excluding timings and absolute paths.
        stable = ('before_after.csv','row_conservation.csv','missing_values.csv',
                  'geographic_representativeness.csv','quality_metrics.csv','year_reconciliation.csv')
        report_comparison = [(n,digest(root/'pass_1'/n),digest(root/'pass_2'/n)) for n in stable]
        write_csv(root/'report_reproducibility.csv',['file','sha256_pass_1','sha256_pass_2','status'],
                  [(n,a,b,'PASS' if a==b else 'FAIL') for n,a,b in report_comparison])
        require(all(a==b for _,a,b in report_comparison), 'Analytical report reproducibility failed')
        write_csv(root/'raw_hashes.csv',['file','sha256_before','sha256_after'],
                  [(n,h,digest(DATA_DIR/n)) for n,h in raw_before.items()])
        publish(work_root/'pass_2',dict(zip(FOLDERS,(INTERMEDIATE_DIR,PROCESSED_DIR,REJECTED_DIR))),
                second,raw_check,marker,run_id)
        status = 'PASS'
    except (Exception, KeyboardInterrupt) as exc:
        error = f'{type(exc).__name__}: {exc}'
        marker.unlink(missing_ok=True)
        print(error, flush=True)
    finally:
        try:
            if root.is_dir():
                save_status(root, results)
                summary = ['# DataPrep execution V1','',f'Status: {status}',f'Run: {run_id}',
                           f'Successful stages: {sum(r[2]=="PASS" for r in results)}/18',
                           f'Seconds: {time.perf_counter()-start:.3f}',f'Error: {error or "none"}',
                           f'Working data: {work_root}',f'Validation marker: {marker}',
                           'Only PASS plus matching current processed hashes authorizes import.']
                atomic_text(root/'execution_summary.md','\n'.join(summary)+'\n')
            print(f'DataPrep {status}\nReports: {root}', flush=True)
        finally:
            lock.unlink(missing_ok=True)
    return 0 if status == 'PASS' else 1


if __name__ == '__main__':
    sys.exit(run())
