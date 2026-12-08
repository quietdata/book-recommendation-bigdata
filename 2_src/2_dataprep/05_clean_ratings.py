"""DataPrep 05 V2: final Ratings reconciliation and consolidation."""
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
from common.config import DATA_DIR, INTERMEDIATE_DIR, PROCESSED_DIR, REJECTED_DIR, DATAPREP_DIR, ENCODING, SEPARATORS, FILES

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


FINAL = HEADER + ['Rating-Type']
TRACE = FIELDS + ['ISBN-Canonical', 'match_method', 'canonical_record']


def run(output_dir=None):
    report = Path(output_dir) if output_dir else DATAPREP_DIR / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    report.mkdir(parents=True, exist_ok=True)
    raw = DATA_DIR / 'Ratings.csv'
    normalized = INTERMEDIATE_DIR / 'Ratings_normalized.csv'
    books = PROCESSED_DIR / 'books_clean.csv'
    users = PROCESSED_DIR / 'users_clean.csv'
    inputs = [DATA_DIR / name for name in FILES] + [normalized, books, users]
    before = {p: sha256(p) for p in inputs}
    book_ids, user_ids = set(), set()
    for row in rows(books, 'Books.csv'):
        isbn = row['ISBN']
        if not isbn or isbn != normalize_isbn(isbn) or isbn in book_ids:
            raise ValueError('Invalid Books reference')
        book_ids.add(isbn)
    for row in rows(users, 'Users.csv'):
        uid = parse_id(row['User-ID'])
        if uid is None or uid in user_ids:
            raise ValueError('Invalid Users reference')
        user_ids.add(uid)
    counts = Counter()
    # First pass: collect compact rating masks and multiplicities per canonical pair.
    pairs = {}
    def source_rows():
        for n, (original, current) in enumerate(zip_longest(rows(raw, 'Ratings.csv', HEADER), rows(normalized, 'Ratings.csv', HEADER)), 1):
            if original is None or current is None or original['User-ID'] != current['User-ID'] or original['Book-Rating'] != current['Book-Rating'] or normalize_isbn(original['ISBN']) != current['ISBN']:
                raise ValueError(f'Raw/normalized mismatch at record {n}')
            uid = parse_id(current['User-ID'])
            rating, error = parse_rating(current['Book-Rating'])
            isbn = current['ISBN']
            canonical, method = '', 'unresolved'
            if isbn in book_ids:
                canonical, method = isbn, 'direct'
            elif re.fullmatch(r'[0-9]{7,9}', isbn) and isbn.zfill(10) in book_ids:
                canonical, method = isbn.zfill(10), 'zero_recovery'
            reasons = []
            if uid not in user_ids: reasons.append('invalid_or_unknown_user')
            if error: reasons.append(error)
            if not canonical: reasons.append('missing_isbn' if not isbn else 'orphan_isbn')
            kind = '' if rating is None else ('implicit' if rating == 0 else 'explicit')
            yield n, original, uid, isbn, rating, kind, canonical, method, reasons
    for n, original, uid, isbn, rating, kind, canonical, method, reasons in source_rows():
        counts['input_rows'] += 1
        counts['input_' + (kind or 'invalid')] += 1
        counts['isbn_changed'] += original['ISBN'] != isbn
        counts[method] += 1
        if reasons: continue
        key = (uid, canonical)
        mask, total = pairs.get(key, (0, 0))
        pairs[key] = (mask | (1 << rating), total + 1)
    # Select the unique explicit rating, otherwise zero; conflicting groups are isolated.
    winners = {}
    # Resolve representative records before writing trace, including earlier implicit rows.
    for n, original, uid, isbn, rating, kind, canonical, method, reasons in source_rows():
        if not reasons:
            key = (uid, canonical)
            mask, total = pairs[key]
            if total > 1 and (mask & ~1).bit_count() <= 1 and rating == mask.bit_length() - 1:
                winners.setdefault(key, n)
    emitted = set()
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    REJECTED_DIR.mkdir(parents=True, exist_ok=True)
    from contextlib import ExitStack
    with tempfile.TemporaryDirectory(dir=PROCESSED_DIR) as tmp:
        stage = Path(tmp)
        names = ['ratings_clean.csv','ratings_implicit.csv','ratings_explicit.csv','ratings_rejected.csv']
        with ExitStack() as stack:
            def writer(path, header, report_file=False):
                f = stack.enter_context(path.open('w', encoding='utf-8-sig' if report_file else ENCODING, newline=''))
                w = csv.writer(f, delimiter=';' if report_file else SEPARATORS['Ratings.csv']); w.writerow(header); return w
            clean, implicit, explicit, rejected = [writer(stage / name, TRACE if i == 3 else FINAL) for i,name in enumerate(names)]
            status = writer(report / 'ratings_row_status.csv', TRACE, True)
            mapping = writer(report / 'ratings_isbn_mapping.csv', ['record','ISBN-Raw','ISBN-Normalized','ISBN-Canonical','match_method'], True)
            conflicts = writer(report / 'ratings_conflicts.csv', TRACE, True)
            active_users, active_books = set(), set()
            for n, original, uid, isbn, rating, kind, canonical, method, reasons in source_rows():
                key = (uid, canonical)
                representative = winners.get(key, '')
                if reasons:
                    state, reason = 'isolated', '|'.join(reasons)
                    counts.update(reasons)
                else:
                    mask, total = pairs[key]
                    explicit_mask = mask & ~1
                    if explicit_mask.bit_count() > 1:
                        state, reason = 'isolated', 'conflicting_explicit_ratings'
                    elif rating != mask.bit_length() - 1:
                        state, reason = 'consolidated', 'explicit_priority'
                    elif key in emitted:
                        state, reason = 'consolidated', 'identical_rating'
                        representative = winners[key]
                    else:
                        state, reason = 'retained', 'canonical_interaction'
                        representative = n
                        emitted.add(key)
                        data = [uid, canonical, rating, kind]
                        clean.writerow(data); (implicit if rating == 0 else explicit).writerow(data)
                        counts[kind] += 1
                        active_users.add(uid); active_books.add(canonical)
                counts[state] += 1
                counts['reason_' + reason] += 1
                trace = [n, original['User-ID'], original['ISBN'], original['Book-Rating'], uid, isbn, rating, kind, state, reason, canonical, method, representative]
                status.writerow(trace)
                mapping.writerow([n, original['ISBN'], isbn, canonical, method])
                if state == 'isolated': rejected.writerow(trace)
                if not reasons and pairs[key][1] > 1: conflicts.writerow(trace)
        counts['active_users'] = len(active_users); counts['active_books'] = len(active_books)
        counts['repeated_pairs'] = sum(total > 1 for mask,total in pairs.values())
        counts['conflicting_explicit_pairs'] = sum((mask & ~1).bit_count() > 1 for mask,total in pairs.values())
        # Re-read published candidates and verify exact partition and uniqueness.
        seen = set(); valid = True; totals = Counter()
        for row in rows(stage / names[0], 'Ratings.csv', FINAL):
            uid = parse_id(row['User-ID']); rating,error = parse_rating(row['Book-Rating']); key = (uid,row['ISBN'])
            valid &= not error and uid in user_ids and row['ISBN'] in book_ids and key not in seen and row['Rating-Type'] == ('implicit' if rating == 0 else 'explicit')
            seen.add(key); totals[row['Rating-Type']] += 1
        partition = True
        for name,kind in [(names[1],'implicit'),(names[2],'explicit')]:
            expected = (r for r in rows(stage / names[0], 'Ratings.csv', FINAL) if r['Rating-Type'] == kind)
            partition &= all(a == b for a,b in zip_longest(expected, rows(stage / name, 'Ratings.csv', FINAL)))
        rejected_count = sum(1 for _ in rows(stage / names[3], 'Ratings.csv', TRACE))
        trace_counts = Counter(); trace_valid = True
        with (report / 'ratings_row_status.csv').open(encoding='utf-8-sig', newline='') as f:
            for n,row in enumerate(csv.DictReader(f, delimiter=';', strict=True),1):
                trace_valid &= int(row['record']) == n and row['status'] in ('retained','consolidated','isolated')
                trace_counts[row['status']] += 1
        after = {p: sha256(p) for p in inputs}
        write_report(report / 'ratings_input_hashes.csv', ['file','sha256_before','sha256_after'], [(str(p),before[p],after[p]) for p in inputs])
        checks = {'CQ01':before == after,'CQ02':valid and partition,'CQ07':valid,'CQ08':valid,'CQ09':len(seen)==counts['retained'],'CQ12':trace_valid and sum(trace_counts.values())==counts['input_rows'] and all(trace_counts[k]==counts[k] for k in ('retained','consolidated','isolated')) and rejected_count==counts['isolated'],'TYPE01':partition and totals['implicit']==counts['implicit'] and totals['explicit']==counts['explicit']}
        write_report(report / 'ratings_quality_checks.csv',['check','status'],[(k,'PASS' if v else 'FAIL') for k,v in checks.items()])
        write_report(report / 'ratings_summary.csv',['indicator','value'],sorted(counts.items()))
        lines = ['Ratings V2 - FINAL','Direct match first; conditional zero recovery; conflicting explicit groups isolated.'] + [f'{k}: {v}' for k,v in sorted(counts.items())] + [f'{k}: {"PASS" if v else "FAIL"}' for k,v in checks.items()]
        (report / 'ratings_summary.txt').write_text('\n'.join(lines)+'\n',encoding='utf-8')
        print('\n'.join(lines)); print(f'Reports: {report}')
        if not all(checks.values()): raise ValueError('Quality checks failed; outputs not published')
        for name in names:
            (stage / name).replace((REJECTED_DIR if name==names[3] else PROCESSED_DIR)/name)
    return report


if __name__ == '__main__':
    run()
