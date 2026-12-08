"""Read-only referential integrity checks for the eight processed CSV files."""
import csv
import hashlib
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common.config import PROCESSED_DIR, DATAPREP_DIR

RATING_FIELDS = ('User-ID', 'ISBN', 'Book-Rating', 'Rating-Type')
SCHEMAS = {
    'books_clean.csv': ('ISBN',),
    'users_clean.csv': ('User-ID',),
    'ratings_clean.csv': RATING_FIELDS,
    'ratings_implicit.csv': RATING_FIELDS,
    'ratings_explicit.csv': RATING_FIELDS,
    'book_enrichment.csv': ('ISBN', 'description_clean', 'description_quality', 'description_is_usable'),
    'book_categories.csv': ('ISBN', 'category'),
    'book_themes.csv': ('ISBN', 'Theme'),
}


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def run(output_dir=None):
    report = Path(output_dir) if output_dir is not None else DATAPREP_DIR / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    report.mkdir(parents=True, exist_ok=True)
    errors = Counter()
    summary = Counter()
    checks = {}
    paths = {name: PROCESSED_DIR / name for name in SCHEMAS}

    def write(name, fields, records):
        with (report / name).open('w', encoding='utf-8-sig', newline='') as stream:
            writer = csv.writer(stream, delimiter=';')
            writer.writerow(fields)
            writer.writerows(records)

    with (report / 'integrity_violations.csv').open('w', encoding='utf-8-sig', newline='') as stream:
        violations = csv.writer(stream, delimiter=';')
        violations.writerow(['check', 'file', 'record', 'key', 'reason'])

        def fail(code, name, record, key, reason):
            errors[code] += 1
            violations.writerow([code, name, record, key, reason])

        def rows(name):
            try:
                with paths[name].open(encoding='utf-8-sig', newline='') as source:
                    reader = csv.reader(source, strict=True)
                    header = next(reader, [])
                    if len(header) != len(set(header)) or not set(SCHEMAS[name]).issubset(header) or (name.startswith('ratings_') and set(header) != set(RATING_FIELDS)):
                        fail('STRUCTURE', name, 0, '', 'invalid_header')
                        return
                    for record, values in enumerate(reader, 1):
                        summary[name] += 1
                        if len(values) != len(header):
                            fail('STRUCTURE', name, record, '', 'invalid_field_count')
                            continue
                        yield record, dict(zip(header, values))
            except (OSError, UnicodeError, csv.Error) as exc:
                fail('STRUCTURE', name, '', '', str(exc))

        def keyset(name, fields, code, parent=None, parent_code=None):
            result = set()
            for record, row in rows(name):
                key = tuple(row[f] for f in fields)
                if any(not v.strip() or v != v.strip() for v in key):
                    fail(code, name, record, key, 'empty_or_untrimmed_key')
                if key in result:
                    fail(code, name, record, key, 'duplicate_key')
                result.add(key)
                if parent is not None and key[0] not in parent:
                    fail(parent_code, name, record, key, 'orphan_isbn')
            return result

        before = {}
        for name, path in paths.items():
            try:
                before[name] = sha256(path)
            except OSError as exc:
                fail('HASH', name, '', '', str(exc))
        books = {k[0] for k in keyset('books_clean.csv', ('ISBN',), 'IR01')}
        users = {k[0] for k in keyset('users_clean.csv', ('User-ID',), 'IR02')}
        enriched = set()
        quality = Counter()
        for record, row in rows('book_enrichment.csv'):
            isbn = row['ISBN']
            if not isbn.strip() or isbn in enriched:
                fail('ENRICHMENT_KEY', 'book_enrichment.csv', record, isbn, 'empty_or_duplicate_isbn')
            enriched.add(isbn)
            if isbn not in books:
                fail('IR05', 'book_enrichment.csv', record, isbn, 'orphan_isbn')
            q = row['description_quality']
            flag = row['description_is_usable'].lower()
            if q not in ('usable', 'limited', 'unusable') or flag != str(q in ('usable', 'limited')).lower() or (q in ('usable', 'limited') and not row['description_clean'].strip()):
                fail('DESCRIPTION_FLAG', 'book_enrichment.csv', record, isbn, 'inconsistent_quality')
            quality[q] += 1
        keyset('book_categories.csv', ('ISBN', 'category'), 'IR07', enriched, 'IR13')
        keyset('book_themes.csv', ('ISBN', 'Theme'), 'IR06', enriched, 'IR13')

        # Store each consolidated pair once; consume it in the appropriate subset.
        pending = {}
        active_books, active_users = set(), set()
        for record, row in rows('ratings_clean.csv'):
            user, isbn, rating, kind = (row[f] for f in RATING_FIELDS)
            key = (user, isbn)
            if isbn not in books or not isbn.strip():
                fail('IR03', 'ratings_clean.csv', record, key, 'orphan_isbn')
            if user not in users or not user.strip():
                fail('IR04', 'ratings_clean.csv', record, key, 'orphan_user')
            if key in pending:
                fail('IR11', 'ratings_clean.csv', record, key, 'duplicate_pair')
            valid = (rating == '0' and kind == 'implicit') or (rating in {str(n) for n in range(1, 11)} and kind == 'explicit')
            if not valid:
                fail('RATING_TYPE', 'ratings_clean.csv', record, key, 'invalid_rating_or_type')
            pending[key] = (rating, kind)
            active_books.add(isbn)
            active_users.add(user)
        for kind in ('implicit', 'explicit'):
            name = f'ratings_{kind}.csv'
            for record, row in rows(name):
                user, isbn, rating, actual = (row[f] for f in RATING_FIELDS)
                key = (user, isbn)
                expected = pending.pop(key, None)
                if expected != (rating, actual) or actual != kind:
                    fail('IR12', name, record, key, 'unexpected_duplicate_or_mismatched_row')
        for key in pending:
            fail('IR12', 'ratings_clean.csv', '', key, 'missing_from_subsets')
        inactive_books = books - active_books
        inactive_users = users - active_users
        write('inactive_books.csv', ['ISBN'], ((x,) for x in sorted(inactive_books)))
        write('inactive_users.csv', ['User-ID'], ((x,) for x in sorted(inactive_users)))
        summary.update({'active_books': len(books & active_books), 'active_users': len(users & active_users), 'inactive_books': len(inactive_books), 'inactive_users': len(inactive_users), 'description_usable': quality['usable'], 'description_limited': quality['limited'], 'description_unusable': quality['unusable'], 'description_absent': len(books - enriched)})
        summary['without_usable_description'] = summary['description_absent'] + quality['unusable']
        write('description_coverage.csv', ['quality', 'books', 'percent_catalog'], ((label, count, round(100 * count / len(books), 6) if books else '') for label, count in [('usable', quality['usable']), ('limited', quality['limited']), ('unusable', quality['unusable']), ('absent', summary['description_absent'])]))
        hashes = []
        for name, path in paths.items():
            try:
                after = sha256(path)
            except OSError as exc:
                after = ''
                fail('HASH', name, '', '', str(exc))
            same = bool(after) and before.get(name) == after
            if not same:
                fail('HASH', name, '', '', 'missing_or_changed_input')
            hashes.append((name, before.get(name, ''), after, same))
        write('integrity_input_hashes.csv', ['file', 'sha256_before', 'sha256_after', 'unchanged'], hashes)

    codes = ['STRUCTURE', 'IR01', 'IR02', 'IR03', 'IR04', 'IR05', 'IR06', 'IR07', 'IR11', 'IR12', 'IR13', 'ENRICHMENT_KEY', 'RATING_TYPE', 'DESCRIPTION_FLAG', 'HASH']
    checks = [(code, 'blocking', 'FAIL' if errors[code] else 'PASS', errors[code]) for code in codes]
    checks += [('IR14', 'vigilance', 'INFO', summary['inactive_books'] + summary['inactive_users']), ('IR15', 'vigilance', 'INFO', summary['without_usable_description'])]
    write('integrity_checks.csv', ['check', 'severity', 'status', 'count'], checks)
    write('integrity_summary.csv', ['indicator', 'value'], sorted(summary.items()))
    lines = ['Referential integrity V1', *[f'{k}: {v}' for k, v in sorted(summary.items())], *[f'{code}: {status}' for code, _, status, _ in checks], f'Reports: {report}']
    (report / 'integrity_summary.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('\n'.join(lines))
    if errors:
        raise RuntimeError('Blocking integrity checks failed; see reports.')
    return report


if __name__ == '__main__':
    run()
