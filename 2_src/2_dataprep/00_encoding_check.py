"""Diagnostic des encodages sources, sans modification des données."""
import csv
import hashlib
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common.config import DATA_DIR, DATAPREP_DIR, FILES

ENCODINGS = ('utf-8', 'latin-1', 'cp1252')
# Indices heuristiques de mojibake, pas des preuves de corruption.
SUSPECT = re.compile(r'[ÃÂ][\u0080-\u00bf\u0152\u0153\u0160\u0161\u0178\u017d\u017e\u2010-\u203a\u20ac\u2122]|â[\u0080-\u00bf\u2010-\u203a\u20ac\u2122]|\ufffd')
CONTROLS = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]')


def inspect_text(text):
    examples = []
    count = 0
    for match in SUSPECT.finditer(text):
        count += 1
        if len(examples) < 5:
            # Ne conserver que le motif, sans contexte personnel.
            examples.append(ascii(match.group()))
    return count, sum(1 for _ in CONTROLS.finditer(text)), ' | '.join(examples)


def inspect_file(path):
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    bom = raw.startswith(b'\xef\xbb\xbf')
    rows = []
    for encoding in ENCODINGS:
        row = dict(file=path.name, bytes=len(raw), sha256=digest,
                   utf8_bom=bom, encoding=encoding, strict_ok=False,
                   suspect_count='', control_count='', examples='', error='',
                   recommendation='', reason='')
        try:
            text = raw.decode(encoding, errors='strict')
            if encoding == 'utf-8' and bom:
                text = text[1:]
            row['strict_ok'] = True
            row['suspect_count'], row['control_count'], row['examples'] = inspect_text(text)
            del text
        except UnicodeDecodeError as exc:
            row['error'] = f'Octet {exc.start}: {exc.reason}'
        rows.append(row)
    utf8, latin, windows = rows
    if utf8['strict_ok']:
        recommended = 'utf-8-sig' if bom else 'utf-8'
        reason = ('UTF-8 strict valide; ASCII seul, encodage historique indéterminé.'
                  if raw.isascii() else 'UTF-8 strict valide; vérifier les motifs suspects résiduels.')
    elif windows['strict_ok'] and latin['control_count'] > windows['control_count']:
        recommended = 'cp1252 (à confirmer)'
        reason = 'UTF-8 invalide; Windows-1252 réduit les caractères de contrôle.'
    else:
        recommended = 'indéterminé (revue manuelle)'
        reason = 'UTF-8 invalide; Latin-1 toujours décodable, preuve insuffisante.'
    for row in rows:
        row['recommendation'] = recommended
        row['reason'] = reason
    return rows


def main():
    report_dir = DATAPREP_DIR / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    report_dir.mkdir(parents=True, exist_ok=False)
    rows = []
    messages = ['DIAGNOSTIC DES ENCODAGES', 'Les sources ne sont pas modifiées.',
                'Les motifs suspects sont des indices, non des preuves.',
                'Les comptes portent sur les caractères du fichier entier, pas sur les lignes CSV.']
    failed = False
    for name in FILES:
        try:
            result = inspect_file(DATA_DIR / name)
            rows.extend(result)
            messages.append(f"\n{name} : {result[0]['recommendation']}")
            messages.append(result[0]['reason'])
            for row in result:
                messages.append(f"  {row['encoding']}: strict={row['strict_ok']}, "
                                f"suspects={row['suspect_count']}, contrôles={row['control_count']} "
                                f"{row['error']}")
            if 'indéterminé' in result[0]['recommendation'] or 'confirmer' in result[0]['recommendation']:
                failed = True
        except OSError as exc:
            failed = True
            messages.append(f'\n{name}: ERREUR : {exc}')
            rows.append(dict(file=name, error=str(exc), recommendation='non analysé'))
    fields = ['file', 'bytes', 'sha256', 'utf8_bom', 'encoding', 'strict_ok',
              'suspect_count', 'control_count', 'examples', 'error', 'recommendation', 'reason']
    with (report_dir / 'encoding_check.csv').open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, delimiter=';')
        writer.writeheader()
        writer.writerows(rows)
    messages.append('\nDiagnostic à examiner avant toute modification de config.py.')
    report = '\n'.join(messages)
    (report_dir / 'encoding_check.txt').write_text(report + '\n', encoding='utf-8')
    print(report)
    print(f'\nRapports : {report_dir}')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
