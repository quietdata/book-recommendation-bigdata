"""DataPrep 05 V1: preliminary Ratings validation, no ISBN reconciliation."""
import csv
import hashlib
import re
import sys
import tempfile
from collections import Counter, defaultdict
from datetime import datetime
from decimal import Decimal, InvalidOperation
from itertools import zip_longest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common.config import DATA_DIR, INTERMEDIATE_DIR, PROCESSED_DIR, DATAPREP_DIR, ENCODING, SEPARATORS, FILES

HEADER = ['User-ID', 'ISBN', 'Book-Rating']
FIELDS = ['record', 'User-ID-Raw', 'ISBN-Raw', 'Book-Rating-Raw', 'User-ID', 'ISBN', 'Book-Rating', 'Rating-Type', 'status', 'reason']


def sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1048576), b''):
            h.update(chunk)
    return h.hexdigest()


def rows(path, source, expected=None):
    with path.open(encoding=ENCODING, newline='') as f:
        reader = csv.reader(f, delimiter=SEPARATORS[source], strict=True)
        header = next(reader)
        if len(set(header)) != len(header) or (expected is not None and header != expected):
            raise ValueError(f'Unexpected header: {path}')
        for number, row in enumerate(reader, 1):
            if len(row) != len(header):
                raise ValueError(f'Invalid structure: {path}, record {number}')
            yield dict(zip(header, row))


def parse_id(value):
    return int(value.strip()) if re.fullmatch(r'[0-9]+', value.strip()) else None


def parse_rating(value):
    if not value.strip():
        return None, 'missing_rating'
    try:
        n = Decimal(value.strip())
    except InvalidOperation:
        return None, 'non_numeric_rating'
    if not n.is_finite():
        return None, 'non_numeric_rating'
    if n != n.to_integral_value():
        return None, 'fractional_rating'
    if not 0 <= n <= 10:
        return None, 'out_of_range_rating'
    return int(n), ''


def normalize_isbn(value):
    value = re.sub(r'[\s\-‐‑]', '', value)
    return value[:-1] + 'X' if value.endswith('x') else value


def write_report(path, header, records):
    with path.open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.writer(f, delimiter=';')
        writer.writerow(header)
        writer.writerows(records)


def run(output_dir=None):
    report = Path(output_dir) if output_dir else DATAPREP_DIR / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    report.mkdir(parents=True, exist_ok=True)
    raw = DATA_DIR / 'Ratings.csv'
    normalized = INTERMEDIATE_DIR / 'Ratings_normalized.csv'
    users = PROCESSED_DIR / 'users_clean.csv'
    inputs = [DATA_DIR / name for name in FILES] + [normalized, users]
    before = {p: sha256(p) for p in inputs}
    user_ids = set()
    for row in rows(users, 'Users.csv'):
        uid = parse_id(row['User-ID'])
        if uid is None or uid in user_ids:
            raise ValueError('Invalid Users reference')
        user_ids.add(uid)
    counts = Counter()
    # Bit masks store observed ratings; counts retain duplicate multiplicity.
    pairs = defaultdict(Counter)
    active = set()
    with tempfile.TemporaryDirectory(dir=INTERMEDIATE_DIR) as tmp:
        stage = Path(tmp)
        candidate = stage / 'ratings_prevalidated.csv'
        isolated = stage / 'ratings_prevalidation_isolated.csv'
        with candidate.open('w', encoding=ENCODING, newline='') as cf, isolated.open('w', encoding=ENCODING, newline='') as jf:
            cw, jw = [csv.writer(f, delimiter=SEPARATORS['Ratings.csv']) for f in (cf, jf)]
            cw.writerow(FIELDS)
            jw.writerow(FIELDS)
            for record, (original, current) in enumerate(zip_longest(rows(raw, 'Ratings.csv', HEADER), rows(normalized, 'Ratings.csv', HEADER)), 1):
                if original is None or current is None:
                    raise ValueError('Raw/normalized row count mismatch')
                if original['User-ID'] != current['User-ID'] or original['Book-Rating'] != current['Book-Rating'] or normalize_isbn(original['ISBN']) != current['ISBN']:
                    raise ValueError(f'Raw/normalized mismatch at record {record}')
                counts['input_rows'] += 1
                uid = parse_id(current['User-ID'])
                rating, error = parse_rating(current['Book-Rating'])
                isbn = current['ISBN']
                reasons = []
                if uid is None:
                    reasons.append('invalid_user_id')
                elif uid not in user_ids:
                    reasons.append('unknown_user_id')
                if error:
                    reasons.append(error)
                if not isbn:
                    reasons.append('missing_isbn')
                counts.update(reasons)
                counts['isbn_changed'] += original['ISBN'] != isbn
                kind = '' if rating is None else ('implicit' if rating == 0 else 'explicit')
                status = 'isolated_preliminary' if reasons else 'pending_books'
                data = [record, original['User-ID'], original['ISBN'], original['Book-Rating'], uid, isbn, rating, kind, status, '|'.join(reasons)]
                if reasons:
                    jw.writerow(data)
                    counts['isolated_rows'] += 1
                else:
                    cw.writerow(data)
                    counts['candidate_rows'] += 1
                    counts[kind] += 1
                    pairs[(uid, isbn)][rating] += 1
                    active.add(uid)
        counts['candidate_users'] = len(active)
        counts['candidate_pairs'] = len(pairs)
        def conflicts():
            for (uid, isbn), notes in pairs.items():
                total = sum(notes.values())
                if total < 2:
                    continue
                explicit = set(notes) - {0}
                duplicate = total - len(notes)
                mixed = 0 in notes and bool(explicit)
                conflict = len(explicit) > 1
                counts['repeated_pairs'] += 1
                counts['same_rating_extra_rows'] += duplicate
                counts['mixed_pairs'] += mixed
                counts['conflicting_explicit_pairs'] += conflict
                yield [uid, isbn, total, '|'.join(f'{n}:{notes[n]}' for n in sorted(notes)), duplicate, mixed, conflict]
        write_report(report / 'ratings_preliminary_conflicts.csv', ['User-ID','ISBN','rows','rating_counts','same_rating_extra_rows','mixed','explicit_conflict'], conflicts())
        del pairs
        after = {p: sha256(p) for p in inputs}
        write_report(report / 'ratings_input_hashes.csv', ['file','sha256_before','sha256_after'], [(str(p), before[p], after[p]) for p in inputs])
        # Read both staged files again, validating structure and row coverage.
        seen = bytearray(counts['input_rows'] + 1)
        valid = True
        totals = Counter()
        for path, expected_status in [(candidate,'pending_books'), (isolated,'isolated_preliminary')]:
            for row in rows(path, 'Ratings.csv', FIELDS):
                n = int(row['record'])
                if not 1 <= n <= counts['input_rows'] or seen[n] or row['status'] != expected_status:
                    valid = False
                else:
                    seen[n] = 1
                totals[expected_status] += 1
                if expected_status == 'pending_books':
                    rating, error = parse_rating(row['Book-Rating'])
                    valid &= not error and parse_id(row['User-ID']) in user_ids and bool(row['ISBN']) and row['Rating-Type'] == ('implicit' if rating == 0 else 'explicit')
        checks = {'CQ01': before == after, 'CQ02_preliminary': valid, 'CQ12_preliminary': sum(seen) == counts['input_rows'] and totals['pending_books'] == counts['candidate_rows'] and totals['isolated_preliminary'] == counts['isolated_rows'], 'CQ07_preliminary': valid, 'IR04_preliminary': valid, 'TYPE01': counts['implicit'] + counts['explicit'] == counts['candidate_rows']}
        write_report(report / 'ratings_quality_checks.csv', ['check','status'], [(k,'PASS' if v else 'FAIL') for k,v in checks.items()])
        for key in ['isolated_rows','candidate_rows','implicit','explicit','repeated_pairs','same_rating_extra_rows','mixed_pairs','conflicting_explicit_pairs']:
            counts[key] += 0
        write_report(report / 'ratings_summary.csv', ['indicator','value'], sorted(counts.items()))
        lines = ['Ratings V1 - PRELIMINARY ONLY', 'No ISBN matching, no deduplication, no final publication.', 'Repeated pairs are measured on prevalidated normalized ISBNs only.', 'Reason counters and conflict indicators may overlap.'] + [f'{k}: {v}' for k,v in sorted(counts.items())] + [f'{k}: {"PASS" if v else "FAIL"}' for k,v in checks.items()]
        (report / 'ratings_summary.txt').write_text('\n'.join(lines)+'\n', encoding='utf-8')
        print('\n'.join(lines))
        print(f'Reports: {report}')
        if not all(checks.values()):
            raise ValueError('Preliminary quality checks failed; outputs not published')
        candidate.replace(INTERMEDIATE_DIR / candidate.name)
        isolated.replace(INTERMEDIATE_DIR / isolated.name)
    return report


if __name__ == '__main__':
    run()
