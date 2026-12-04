"""DataPrep 01 : contrôle et réparation structurelle, sans nettoyage métier."""
import csv
import hashlib
import json
import re
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common.config import (DATA_DIR, INTERMEDIATE_DIR, REJECTED_DIR,
                           DATAPREP_DIR, FILES, ENCODING, SEPARATORS)

HEADERS = {
    'Books.csv': 'ISBN,Book-Title,Book-Author,Year-Of-Publication,Publisher,Image-URL-S,Image-URL-M,Image-URL-L',
    'Users.csv': 'User-ID,Location,Age',
    'Ratings.csv': 'User-ID,ISBN,Book-Rating',
    'BookCrossingThemes.csv': 'Book-Title,Book-Author,User-ID,ISBN,Book-Rating,Year-Of-Publication,Publisher,Location,Age,category,description,num_words,num_chars,cleaned_description,Theme',
}
TRACE = ['file', 'record', 'physical_line_start', 'physical_line_end',
         'reason', 'before_json', 'after_json']


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def classify(name, row, width):
    """Retourne statut, motif et ligne (ou None pour un rejet)."""
    if len(row) != width:
        return 'isolated', 'incorrect_field_count', None
    if name != 'Books.csv':
        return 'unchanged', '', row
    # Signature du décalage observé : année dans auteur, trois URL
    # décalées, dernière cellule vide, titre et auteur fusionnés.
    shifted = (re.fullmatch(r'[0-9]{4}', row[2]) is not None
               and not row[3].isdigit()
               and all(v.startswith(('http://', 'https://')) for v in row[4:7])
               and row[7] == '')
    if shifted:
        marker = '\\";'
        if row[1].count(marker) == 1 and row[1].endswith('"'):
            title, author = row[1][:-1].split(marker)
            # Les trois URL doivent correspondre à l'ISBN et à leur taille.
            suffixes = ['THUMBZZZ.jpg', 'MZZZZZZZ.jpg', 'LZZZZZZZ.jpg']
            if title.strip() and author.strip() and all(
                f'/P/{row[0]}.01.{suffix}' in url
                for url, suffix in zip(row[4:7], suffixes)
            ):
                return 'repaired', 'shifted_book_fields', [row[0], title, author, *row[2:7]]
        return 'isolated', 'uncertain_book_shift', None
    # Autre indice structurel : année non numérique et URL dans éditeur.
    if not row[3].isdigit() and row[4].startswith(('http://', 'https://')):
        return 'isolated', 'suspected_book_shift', None
    return 'unchanged', '', row


def run(output_dir=None):
    report = Path(output_dir) if output_dir else DATAPREP_DIR / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    report.mkdir(parents=True, exist_ok=True)
    INTERMEDIATE_DIR.mkdir(parents=True, exist_ok=True)
    REJECTED_DIR.mkdir(parents=True, exist_ok=True)
    if set(FILES) != set(HEADERS) or len(FILES) != len(HEADERS):
        raise ValueError('Liste des sources inattendue')
    before = {name: sha256(DATA_DIR / name) for name in FILES}
    summaries = []
    # Aucun fichier intermédiaire publié avant validation de toutes les sources.
    with tempfile.TemporaryDirectory(dir=INTERMEDIATE_DIR) as tmp:
        stage = Path(tmp)
        with (stage / 'structural_repairs.csv').open('w', encoding='utf-8-sig', newline='') as repairs, \
             (stage / 'structural_rejected.csv').open('w', encoding='utf-8-sig', newline='') as rejected:
            rw, jw = csv.writer(repairs, delimiter=';'), csv.writer(rejected, delimiter=';')
            rw.writerow(TRACE)
            jw.writerow(TRACE)
            for name in FILES:
                header = HEADERS[name].split(',')
                counts = dict(unchanged=0, repaired=0, isolated=0)
                total = 0
                with (DATA_DIR / name).open(encoding=ENCODING, newline='') as src, \
                     (stage / (Path(name).stem + '_structural.csv')).open('w', encoding='utf-8', newline='') as dst:
                    reader = csv.reader(src, delimiter=SEPARATORS[name], strict=True)
                    writer = csv.writer(dst, delimiter=SEPARATORS[name])
                    if next(reader, None) != header:
                        raise ValueError(f'{name}: en-tête inattendu')
                    writer.writerow(header)
                    while True:
                        start = reader.line_num + 1
                        try:
                            row = next(reader)
                        except StopIteration:
                            break
                        except csv.Error as exc:
                            raise ValueError(f'{name}: CSV illisible vers ligne {start}; arrêt sans publication') from exc
                        total += 1
                        status, reason, fixed = classify(name, row, len(header))
                        counts[status] += 1
                        if fixed is not None:
                            if len(fixed) != len(header):
                                raise ValueError('Réparation de largeur incorrecte')
                            writer.writerow(fixed)
                        if status != 'unchanged':
                            trace = [name, total, start, reader.line_num, reason,
                                     json.dumps(row, ensure_ascii=False),
                                     json.dumps(fixed, ensure_ascii=False)]
                            (rw if status == 'repaired' else jw).writerow(trace)
                if total != sum(counts.values()):
                    raise ValueError(f'{name}: conservation non vérifiée')
                summaries.append(dict(file=name, source_records=total, **counts,
                                      output_records=counts['unchanged'] + counts['repaired'],
                                      sha256_before=before[name]))
        for item in summaries:
            item['sha256_after'] = sha256(DATA_DIR / item['file'])
            if item['sha256_before'] != item['sha256_after']:
                raise ValueError('Source modifiée pendant le traitement')
        # Vérification indépendante des fichiers intermédiaires écrits.
        for item in summaries:
            name = item['file']
            with (stage / (Path(name).stem + '_structural.csv')).open(encoding='utf-8', newline='') as src:
                reader = csv.reader(src, delimiter=SEPARATORS[name], strict=True)
                header = HEADERS[name].split(',')
                if next(reader) != header:
                    raise ValueError('En-tête de sortie incorrect')
                count = 0
                for row in reader:
                    if len(row) != len(header):
                        raise ValueError('Largeur de sortie incorrecte')
                    count += 1
                if count != item['output_records']:
                    raise ValueError('Nombre de sorties incorrect')
        with (report / 'structural_summary.csv').open('w', encoding='utf-8-sig', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=list(summaries[0]), delimiter=';')
            writer.writeheader()
            writer.writerows(summaries)
        lines = ['Réparation structurelle — UTF-8', 'Empreintes sources inchangées ; conservation vérifiée.']
        for item in summaries:
            lines.append(f"{item['file']}: source={item['source_records']}, conformes={item['unchanged']}, réparées={item['repaired']}, isolées={item['isolated']}, sortie={item['output_records']}")
        for name in FILES:
            filename = Path(name).stem + '_structural.csv'
            (stage / filename).replace(INTERMEDIATE_DIR / filename)
        # Copie plutôt que rename : les dossiers peuvent être sur des volumes distincts.
        import shutil
        shutil.copyfile(stage / 'structural_repairs.csv', report / 'structural_repairs.csv')
        shutil.copyfile(stage / 'structural_rejected.csv', REJECTED_DIR / 'structural_rejected.csv')
        (report / 'structural_summary.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('\n'.join(lines))
    print(f'Rapports : {report}')
    return report


if __name__ == '__main__':
    run()
