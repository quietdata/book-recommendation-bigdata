import sys
import os
import subprocess
from pathlib import Path
from datetime import datetime
import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR.parent))
from common.config import DATA_DIR, AUDIT_DIR, FILES

STEPS = [
    ('01_inventory.py', 'inventory'),
    ('02_missing_values.py', 'missing_values'),
    ('03_duplicates.py', 'duplicates'),
    ('04_validity.py', 'validity'),
    ('05_relationships.py', 'relationships'),
    ('06_descriptive_analysis.py', 'descriptive_analysis'),
    ('07_feasibility.py', 'feasibility'),
]

# Isoler les exports de chaque script sans modifier les scripts validés.
# La configuration est modifiée uniquement en mémoire dans le sous-processus.
LAUNCHER = '''
import sys
import runpy
from pathlib import Path
script = Path(sys.argv[1])
sys.path.insert(0, str(script.parent.parent))
import common.config as config
config.AUDIT_DIR = Path(sys.argv[2])
sys.argv = [str(script)]
runpy.run_path(str(script), run_name="__main__")
'''


def run_audit():
    missing = [name for name in FILES if not (DATA_DIR / name).is_file()]
    missing += [name for name, _ in STEPS if not (SCRIPT_DIR / name).is_file()]
    if missing:
        print('Fichiers absents :', ', '.join(missing))
        return 1

    report_dir = AUDIT_DIR / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    report_dir.mkdir(parents=True, exist_ok=False)
    results = []

    for script, report in STEPS:
        print(f'Exécution : {script}', flush=True)
        staging = report_dir / '_temporary' / report
        staging.mkdir(parents=True)
        env = os.environ.copy()
        env['AUDIT_REPORT_DIR'] = str(staging)
        txt_name = f'{report}.txt'
        csv_name = f'{report}.csv'
        with (report_dir / txt_name).open('w', encoding='utf-8') as output:
            process = subprocess.run(
                [sys.executable, '-X', 'utf8', '-c', LAUNCHER,
                 str(SCRIPT_DIR / script), str(staging)],
                cwd=SCRIPT_DIR, stdout=output, stderr=subprocess.STDOUT,
                env=env,
            )
        candidates = list(staging.rglob(csv_name))
        csv_ok = len(candidates) == 1 and candidates[0].stat().st_size > 0
        status = 'OK' if process.returncode == 0 and csv_ok else 'ERREUR'
        if status == 'OK':
            candidates[0].replace(report_dir / csv_name)
            # Supprimer uniquement les dossiers temporaires devenus vides.
            for folder in sorted((p for p in staging.rglob('*') if p.is_dir()),
                                 key=lambda p: len(p.parts), reverse=True):
                if not any(folder.iterdir()):
                    folder.rmdir()
            if not any(staging.iterdir()):
                staging.rmdir()
        else:
            with (report_dir / txt_name).open('a', encoding='utf-8') as output:
                output.write(f'\nCode retour : {process.returncode}; CSV trouvés : {len(candidates)}; CSV non vide et unique : {csv_ok}\n')
        results.append({'Script': script, 'Statut': status,
                        'Code_retour': process.returncode, 'Rapport': txt_name,
                        'CSV': csv_name if status == 'OK' else '',
                        'CSV_unique_non_vide': csv_ok})
        print(f'  {status}', flush=True)

    temporary = report_dir / '_temporary'
    if temporary.exists() and not any(temporary.iterdir()):
        temporary.rmdir()
    pd.DataFrame(results).to_csv(report_dir / 'execution_status.csv',
                                 index=False, encoding='utf-8-sig', sep=';')
    failures = sum(row['Statut'] != 'OK' for row in results)
    summary = ['# Bilan technique de l’audit', '',
               f'Scripts réussis : {len(results) - failures}/{len(results)}', '',
               '| Script | Statut | Rapport TXT | Rapport CSV |', '|---|---|---|---|']
    summary.extend(f"| {r['Script']} | {r['Statut']} | {r['Rapport']} | {r['CSV']} |" for r in results)
    summary.extend(['', 'OK signifie : code retour nul et CSV unique non vide.',
                    'Ce statut ne constitue pas une validation métier.'])
    (report_dir / 'execution_summary.md').write_text('\n'.join(summary) + '\n', encoding='utf-8')
    print(f'\nRapports : {report_dir}')
    return int(failures > 0)


if __name__ == '__main__':
    sys.exit(run_audit())
