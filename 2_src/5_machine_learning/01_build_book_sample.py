"""Build a reproducible candidate sample without modifying DataPrep outputs."""
import csv
import hashlib
import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SEED = 42
FILES = {
    'books_clean.csv', 'book_enrichment.csv', 'book_categories.csv',
    'book_themes.csv', 'users_clean.csv', 'ratings_clean.csv',
    'ratings_explicit.csv', 'ratings_implicit.csv',
}
THEMES = (
    'crime thrillers and detective drama', 'space adventures', 'epic fantasy',
    'family dynamics and relationships', 'spiritual and self-help',
    'humor, satire and comics',
)
QUOTAS = {'usable': 60, 'limited': 20, 'unusable': 5, 'absent': 15}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_dataprep(root):
    """Fail closed before reading the bibliographic CSV files."""
    lines = (root / '1_data/DATAPREP_VALIDATED.txt').read_text(encoding='utf-8-sig').splitlines()
    require(len(lines) == 10 and lines[0] == 'PASS', 'Invalid DataPrep marker')
    require(re.fullmatch(r'run_id=\d{8}_\d{6}_\d{6}', lines[1]), 'Invalid run_id')
    hashes = {}
    for line in lines[2:]:
        name, sep, digest = line.partition('=')
        require(sep and name in FILES and name not in hashes and
                re.fullmatch(r'[0-9a-fA-F]{64}', digest), 'Invalid hash entry')
        hashes[name] = digest.lower()
    require(set(hashes) == FILES, 'Unexpected file set')
    for name in sorted(FILES):
        h = hashlib.sha256()
        with (root / '1_data/processed' / name).open('rb') as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b''):
                h.update(block)
        require(h.hexdigest() == hashes[name], f'Hash mismatch: {name}')
        print(f'{name}: PASS')
    return lines[1].split('=', 1)[1]


def read_rows(folder, name):
    with (folder / name).open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def by_isbn(rows):
    result = {}
    for row in rows:
        isbn = row['ISBN']
        require(isbn and isbn not in result, f'Empty or duplicate ISBN: {isbn}')
        result[isbn] = row
    return result


def associations(rows, field, books):
    result = defaultdict(set)
    for row in rows:
        require(row['ISBN'] in books, 'Orphan association')
        if row[field].strip():
            result[row['ISBN']].add(row[field].strip())
    return result


def build_sample(folder):
    books = by_isbn(read_rows(folder, 'books_clean.csv'))
    enrichment = by_isbn(read_rows(folder, 'book_enrichment.csv'))
    require(set(enrichment) <= set(books), 'Orphan enrichment')
    categories = associations(read_rows(folder, 'book_categories.csv'), 'category', books)
    themes = associations(read_rows(folder, 'book_themes.csv'), 'Theme', books)
    groups = defaultdict(list)
    for isbn in sorted(books):
        quality = enrichment[isbn]['description_quality'] if isbn in enrichment else 'absent'
        require(quality in QUOTAS, f'Unknown quality: {quality}')
        groups[quality].append(isbn)
    rng = random.Random(SEED)
    selected = []
    used = set()
    editions = set()
    authors = Counter()

    keys = {isbn: tuple(' '.join(b[k].casefold().split()) for k in ('Book-Title', 'Book-Author'))
            for isbn, b in books.items()}

    def edition_key(isbn):
        return keys[isbn]

    def pick(pool, count, label):
        # Prefer new authors; reject identical normalized title/author pairs.
        candidates = sorted(pool)
        rng.shuffle(candidates)
        for _ in range(count):
            isbn = None
            best_count = float('inf')
            for i in candidates:
                if i in used or edition_key(i) in editions:
                    continue
                count_for_author = authors[edition_key(i)[1]]
                if count_for_author < best_count:
                    isbn, best_count = i, count_for_author
                    if best_count == 0:
                        break
            require(isbn is not None, f'Insufficient candidates: {label}')
            used.add(isbn)
            editions.add(edition_key(isbn))
            authors[edition_key(isbn)[1]] += 1
            selected.append((isbn, label))

    # Global word-count quartiles from the previous analysis guide length diversity.
    # Each theme contributes 3 short, 4 medium and 3 long descriptions.
    for theme in THEMES:
        pool = [i for i in groups['usable'] if theme in themes[i]]
        for label, low, high, count in [('short', 20, 37, 3), ('medium', 38, 153, 4), ('long', 154, float('inf'), 3)]:
            pick([i for i in pool if low <= int(enrichment[i]['description_word_count']) <= high], count, f'{theme} / {label}')
    for quality in ('limited', 'unusable', 'absent'):
        pick(groups[quality], QUOTAS[quality], quality)

    sample = []
    for isbn, stratum in selected:
        b, e = books[isbn], enrichment.get(isbn, {})
        quality = e.get('description_quality', 'absent')
        sample.append({
            'isbn': isbn, 'title': b['Book-Title'], 'author': b['Book-Author'],
            'publisher': b['Publisher'], 'categories': sorted(categories[isbn]),
            'themes': sorted(themes[isbn]), 'description_raw': e.get('description_raw') or None,
            'description_clean': e.get('description_clean') or None,
            'description_quality': quality,
            'description_word_count': int(e['description_word_count']) if e else None,
            'description_language': e.get('description_language') or None,
            'selection_stratum': stratum,
        })
    require(len(sample) == len({r['isbn'] for r in sample}) == 100, 'Invalid sample size or duplicate ISBN')
    require(Counter(r['description_quality'] for r in sample) == QUOTAS, 'Invalid quotas')
    return sample


def main():
    run_id = verify_dataprep(ROOT)
    folder = ROOT / '1_data/processed'
    sample = build_sample(folder)
    require(sample == build_sample(folder), 'Sample is not reproducible')
    # Recheck source integrity before publication.
    require(verify_dataprep(ROOT) == run_id, 'DataPrep run changed')
    target = ROOT / '1_data/intermediate/books_sample_candidate.json'
    payload = json.dumps({'run_id': run_id, 'seed': SEED, 'books': sample}, ensure_ascii=False, indent=2) + '\n'
    if target.exists():
        require(target.read_text(encoding='utf-8') == payload, 'Candidate already exists with different content; no overwrite')
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('x', encoding='utf-8', newline='\n') as stream:
            stream.write(payload)
    for quality, count in QUOTAS.items():
        print(f'{quality}: {count}')
    print('Unique ISBNs: 100')
    print('Reproducibility: PASS')
    print(f'Candidate: {target}')
    print('OVERALL STATUS: PASS (manual review pending)')


if __name__ == '__main__':
    main()
