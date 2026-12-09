"""Prepare reproducible E5 passages without changing validated source data."""
import csv
import hashlib
import importlib.util
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERSION = '1.0'
MODEL = 'intfloat/multilingual-e5-base'


def load_sample_module():
    # Reuse the validated integrity check and sampling implementation.
    path = Path(__file__).with_name('01_build_book_sample.py')
    spec = importlib.util.spec_from_file_location('book_sample', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def normalize(text):
    return ' '.join((text or '').split())


def remove_repeated_sentences(text):
    # Split at sentence boundaries, including missing spaces after punctuation.
    parts = re.split(r'(?<=[.!?])\s+|(?<=[.!?])(?=[A-Z][a-z])', text)
    seen, kept = set(), []
    for part in parts:
        key = normalize(part).casefold()
        if len(key.split()) >= 8 and key in seen:
            continue
        seen.add(key)
        kept.append(part)
    return ' '.join(kept), len(kept) != len(parts)


def prepare(book, language_uncertain=False):
    quality = book['description_quality']
    if quality not in {'usable', 'limited', 'unusable', 'absent'}:
        raise ValueError(f'Unknown description quality: {quality}')
    text = normalize(book['description_clean'])
    flags = []
    # R07: preserve uncertainty rather than guessing a language.
    if text and (language_uncertain or len(text.split()) < 5):
        flags.append('language_uncertain')
    # R08: conservative signal for biographical opening; not a classifier.
    if re.match(r'^.{2,100}\(born\b[^)]*\)\s+is\b', text, re.I):
        flags.append('possible_author_biography')
    # R09: narrow signal for explicit authorship statements.
    author = normalize(book['author']).casefold()
    match = re.search(r'\b(?:book|novel)\s+written by (?:American |British )?(?:writer |author )?([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3})(?=[,.])', text)
    if match and normalize(match.group(1)).casefold() != author:
        flags.append('possible_author_mismatch')
    # R03: only recognize narrow, non-descriptive commercial patterns.
    commercial = bool(re.fullmatch(r'(?:more information to be announced soon\b.*|after all, this is just a taste[.!"\s-]*book jacket[.!]?|sample text[.!]?|donated[.!]?|now a motion picture[.!]?)', text, re.I))
    if commercial:
        flags.append('non_descriptive_text')
    # R04: remove exact repeated long sentences from the derived text only.
    text, repeated = remove_repeated_sentences(text)
    if repeated:
        flags.append('repeated_sentences_removed')
    metadata = [f"Title: {normalize(book['title'])}", f"Author: {normalize(book['author'])}"]
    if book['categories']:
        metadata.append('Categories: ' + ', '.join(book['categories']))
    if not text or quality in {'absent', 'unusable'} or commercial:
        strategy = 'metadata_only'
        passage = '\n'.join(metadata)
    elif quality == 'limited':
        strategy = 'description_metadata'
        passage = '\n'.join(metadata + ['Description: ' + text])
    else:
        strategy = 'description_only'
        passage = text
    return {**book, 'vectorization_strategy': strategy, 'quality_flags': flags,
            'description_used': strategy != 'metadata_only',
            'embedding_text': 'passage: ' + passage, 'preparation_version': VERSION}


def main():
    sample_module = load_sample_module()
    run_id = sample_module.verify_dataprep(ROOT)
    folder = ROOT / '1_data/intermediate'
    source = folder / 'books_sample_candidate.json'
    raw = source.read_bytes()
    candidate = json.loads(raw)
    # Confirm that the candidate is exactly the reproducible source selection.
    expected = sample_module.build_sample(ROOT / '1_data/processed')
    sample_module.require(candidate == {'run_id': run_id, 'seed': sample_module.SEED, 'books': expected},
                          'Candidate differs from validated source selection')
    with (ROOT / '1_data/processed/book_enrichment.csv').open(encoding='utf-8-sig', newline='') as stream:
        uncertainty = {r['ISBN']: r['description_language_uncertain'].strip().casefold() in {'true', '1'} for r in csv.DictReader(stream)}
    books = [prepare(b, uncertainty.get(b['isbn'], False)) for b in expected]
    sample_module.require(len(books) == 100 and all(b['embedding_text'].startswith('passage: ') and b['embedding_text'][9:].strip() for b in books), 'Invalid passages')
    sample_module.require(books == [prepare(b, uncertainty.get(b['isbn'], False)) for b in expected], 'Non-reproducible preparation')
    sample_module.require(sample_module.verify_dataprep(ROOT) == run_id and source.read_bytes() == raw, 'Source changed during preparation')
    payload = json.dumps({'run_id': run_id, 'seed': sample_module.SEED, 'model': MODEL,
                          'candidate_sha256': hashlib.sha256(raw).hexdigest(), 'books': books}, ensure_ascii=False, indent=2) + '\n'
    target = folder / 'books_sample_prepared.json'
    if target.exists():
        sample_module.require(target.read_text(encoding='utf-8') == payload, 'Prepared file differs; no overwrite')
    else:
        with target.open('x', encoding='utf-8', newline='\n') as stream:
            stream.write(payload)
    for strategy, count in sorted(Counter(b['vectorization_strategy'] for b in books).items()):
        print(f'{strategy}: {count}')
    for flag, count in sorted(Counter(f for b in books for f in b['quality_flags']).items()):
        print(f'{flag}: {count}')
    print('Prepared passages: 100')
    print('Reproducibility: PASS')
    print(f'Prepared: {target}')
    print('OVERALL STATUS: PASS (prepared text review pending)')


if __name__ == '__main__':
    main()
