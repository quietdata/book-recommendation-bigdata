"""DataPrep 02 - Normalisation sans suppression ni fusion des lignes."""
import csv
import hashlib
import re
import sys
import tempfile
from collections import Counter, defaultdict
from datetime import datetime
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common.config import INTERMEDIATE_DIR, DATAPREP_DIR, FILES, SEPARATORS

FIELDS = {
    'Books.csv': ['Book-Title', 'Book-Author', 'Publisher'],
    'Users.csv': ['Location'],
    'Ratings.csv': [],
    'BookCrossingThemes.csv': ['Book-Title', 'Book-Author', 'Publisher', 'Location', 'description', 'category', 'Theme'],
}
SUSPECT = re.compile(r'\ufffd|[\x80-\x9f]|Ã[?Â©§]|Â[©®]|â€')


def sha256(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest() if hasattr(hashlib, 'file_digest') else _hash(f)


def _hash(f):
    h = hashlib.sha256()
    for chunk in iter(lambda: f.read(1048576), b''):
        h.update(chunk)
    return h.hexdigest()


def normalize_isbn(value):
    value = re.sub(r'[\s\-‐‑]', '', value)
    return value[:-1] + 'X' if value.endswith('x') else value


def isbn_status(value):
    if not value:
        return 'missing'
    if re.fullmatch(r'[0-9]{9}[0-9X]', value):
        digits = [10 if c == 'X' else int(c) for c in value]
        return 'valid10' if sum((10-i)*d for i,d in enumerate(digits)) % 11 == 0 else 'bad_checksum10'
    if re.fullmatch(r'[0-9]{13}', value):
        if not value.startswith(('978', '979')):
            return 'bad_prefix13'
        return 'valid13' if sum(int(c)*(1 if i%2 == 0 else 3) for i,c in enumerate(value)) % 10 == 0 else 'bad_checksum13'
    return 'atypical_format'


def normalize_spaces(value, multiline=False):
    if multiline:
        value = value.replace('\r\n', '\n').replace('\r', '\n')
        return '\n'.join(re.sub(r'[^\S\n]+', ' ', line).strip() for line in value.split('\n')).strip()
    return re.sub(r'\s+', ' ', value).strip()


@lru_cache(maxsize=16384)
def normalize_text_details(value, multiline=False):
    import ftfy
    # Stabiliser les espaces AVANT ftfy, puis vérifier le résultat complet.
    current = normalize_spaces(value, multiline)
    candidate = ftfy.fix_encoding(current)
    seen = {current}
    for _ in range(16):
        if candidate.count('\ufffd') > current.count('\ufffd'):
            return current, candidate, True
        following = normalize_spaces(candidate, multiline)
        if following == current:
            return current, current, False
        if following in seen:
            raise ValueError('Cycle de normalisation textuelle')
        seen.add(following)
        current = following
        candidate = ftfy.fix_encoding(current)
    raise ValueError('Normalisation textuelle non convergente après 16 étapes')


def normalize_text(value, multiline=False):
    return normalize_text_details(value, multiline)[0]


def run(output_dir=None):
    import ftfy
    report = Path(output_dir) if output_dir else DATAPREP_DIR / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    report.mkdir(parents=True, exist_ok=True)
    if set(FILES) != set(FIELDS):
        raise ValueError('Liste des sources inattendue')
    inputs = {n: INTERMEDIATE_DIR / (Path(n).stem + '_structural.csv') for n in FILES}
    hashes = {n: sha256(p) for n,p in inputs.items()}
    summaries = []
    with tempfile.TemporaryDirectory(dir=INTERMEDIATE_DIR) as tmp:
        stage = Path(tmp)
        with (stage/'isbn_mapping.csv').open('w', encoding='utf-8-sig', newline='') as mf, (stage/'isbn_collisions.csv').open('w', encoding='utf-8-sig', newline='') as cf, (stage/'text_repairs.csv').open('w', encoding='utf-8-sig', newline='') as tf:
            mapping, collisions, text = [csv.writer(f, delimiter=';') for f in (mf,cf,tf)]
            mapping.writerow(['file','record','original','normalized','status','reason'])
            collisions.writerow(['file','normalized','original','occurrences'])
            text.writerow(['file','record','field','original','normalized','reason','residual_suspect','ftfy_candidate','ftfy_refused'])
            for name, path in inputs.items():
                counts = Counter()
                variants = defaultdict(Counter)
                out = stage / (Path(name).stem + '_normalized.csv')
                with path.open(encoding='utf-8', newline='') as src, out.open('w', encoding='utf-8', newline='') as dst:
                    reader = csv.reader(src, delimiter=SEPARATORS[name], strict=True)
                    writer = csv.writer(dst, delimiter=SEPARATORS[name])
                    header = next(reader)
                    if len(header) != len(set(header)) or not set(FIELDS[name]).issubset(header) or (name != 'Users.csv' and 'ISBN' not in header):
                        raise ValueError(f'{name}: en-tête inattendu')
                    writer.writerow(header)
                    indexes = [(header.index(f), f) for f in FIELDS[name]]
                    isbn_idx = header.index('ISBN') if 'ISBN' in header else None
                    for record, row in enumerate(reader, 1):
                        if len(row) != len(header):
                            raise ValueError(f'{name}: structure invalide, enregistrement {record}')
                        counts['input_rows'] += 1
                        if isbn_idx is not None:
                            old = row[isbn_idx]
                            new = normalize_isbn(old)
                            status = isbn_status(new)
                            counts[status] += 1
                            if normalize_isbn(new) != new:
                                raise ValueError('ISBN non idempotent')
                            if new:
                                variants[new][old] += 1
                            if old != new or status not in ('valid10','valid13'):
                                mapping.writerow([name,record,old,new,status,'format_normalization' if old != new else 'validation_only'])
                            counts['isbn_changed'] += old != new
                            row[isbn_idx] = new
                        for idx, field in indexes:
                            old = row[idx]
                            new, candidate, refused = normalize_text_details(old, field == 'description')
                            counts['ftfy_refused_fields'] += refused
                            counts['ftfy_accepted_fields'] += new != normalize_spaces(old, field == 'description')
                            if new.count('\ufffd') > old.count('\ufffd'):
                                raise ValueError('Nouveau caractère de remplacement')
                            if normalize_text(new, field == 'description') != new:
                                raise ValueError(f'{name}: texte non idempotent, enregistrement {record}, {field}')
                            suspect = refused or bool(SUSPECT.search(new))
                            counts['residual_suspect_fields'] += suspect
                            if old != new or suspect or refused:
                                text.writerow([name,record,field,old,new,'ftfy_refused_new_replacement' if refused else ('text_normalization' if old != new else 'review_only'),suspect,candidate,refused])
                            counts['text_changed_fields'] += old != new
                            row[idx] = new
                        writer.writerow(row)
                        counts['output_rows'] += 1
                for normalized, originals in variants.items():
                    if len(originals) > 1:
                        counts['collision_keys'] += 1
                        for original, occurrences in sorted(originals.items()):
                            collisions.writerow([name,normalized,original,occurrences])
                with out.open(encoding='utf-8', newline='') as f:
                    check = csv.reader(f, delimiter=SEPARATORS[name], strict=True)
                    if next(check) != header or sum(1 for r in check if len(r) == len(header)) != counts['input_rows']:
                        raise ValueError(f'{name}: contrôle de sortie échoué')
                summaries.append(dict(file=name, **{k: counts[k] for k in ['input_rows','output_rows','isbn_changed','missing','valid10','valid13','bad_checksum10','bad_checksum13','bad_prefix13','atypical_format','collision_keys','text_changed_fields','residual_suspect_fields','ftfy_refused_fields','ftfy_accepted_fields']}, sha256_before=hashes[name], sha256_after=sha256(path)))
                if summaries[-1]['sha256_before'] != summaries[-1]['sha256_after']:
                    raise ValueError(f'{name}: entrée modifiée')
        with (stage/'normalization_summary.csv').open('w', encoding='utf-8-sig', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(summaries[0]), delimiter=';')
            w.writeheader(); w.writerows(summaries)
        lines = [f'Normalisation V3 - ftfy {ftfy.__version__}', 'Collisions : variantes originales distinctes dans un même fichier. Aucun rapprochement ni ajout de zéro.', 'Motifs résiduels : indicateur heuristique non exhaustif, incluant les refus.', 'Espaces stabilisés avant ftfy ; convergence contrôlée ; toute augmentation du nombre de caractères U+FFFD par étape est refusée.']
        for s in summaries:
            lines.append(str(s))
        (stage/'normalization_summary.txt').write_text('\n'.join(lines)+'\n', encoding='utf-8')
        for p in stage.iterdir():
            p.replace((INTERMEDIATE_DIR if p.name.endswith('_normalized.csv') else report)/p.name)
    print('\n'.join(lines))
    print(f'Rapports : {report}')
    return report


if __name__ == '__main__':
    run()
