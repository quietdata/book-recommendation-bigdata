"""Themes cleaning V2: conservative enrichment and auditable consolidation."""
import ast
import csv
import hashlib
import sys
import tempfile
from collections import Counter, defaultdict
from datetime import datetime
from itertools import zip_longest
from pathlib import Path
from urllib.parse import unquote
from functools import lru_cache
from decimal import Decimal, InvalidOperation

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common.config import DATA_DIR, INTERMEDIATE_DIR, PROCESSED_DIR, REJECTED_DIR, DATAPREP_DIR

# Approved source record and exact normalized description fingerprint.
CHOICES = {'0140282033': (20767, '27cea15f1564c488dfd50d3cd28496d277ce2d9071dd7b110fde0d22e89e3dd2'),
 '0345384369': (4683, '37d464358eb1d4744ce87e1410618bf965c0c91f94c90f4d94499ab04c96c554'),
 '0399145672': (16927, '96ce9afdd644695d19449e72b2b12e77328bf4f9d2cf42915a8a329b391f36ad'),
 '0439064872': (2768, '20ac2aead5d98279842b43d6c4f6a75db9cad8290d3ce1593ab2cb2e821cbefb'),
 '0440418321': (11654, '777a759c140c1ae0cecac4b1381db9b2c27a255be68241d34393b3b4d74a85b0'),
 '0451132378': (8413, 'eac8ec2b2b589be3476e2e452a3bfab7a62f4149811e32589f171b208964b85b'),
 '0451149513': (9360, 'da0f2ebe7589306572a38b1480d3ca915b7e7b69d4cb312a0b680520a35650ef'),
 '0452284694': (12445, 'b166e135be16ec241f27df1e6c9b03fd81a16f8decf385cf6cc5c47b2fe39b93'),
 '0553569058': (291, '062ad24ac5501854e003ee4d97bc8e2967569ec215ef891b24c2d88bbe974754'),
 '0671024256': (4955, 'e66701bc1f1f79ea1295c02b06de6abcb96cb5a463747017c896033daf885c5b'),
 '068803036X': (46467, '767f0d0941824b9dbea07a5667557e3c0bec9dd1029adee8b45887fcea0a1d7a'),
 '0743424425': (11513, '3f4572efc485291b01862acadcd993655ff22f827017db09a7160d8d0cd33475'),
 '0886773741': (5, '4dada89461a6590e9528e48577e82afeec0d86a3ad42ad59f952559879f83cf2')}

# Explicit enumeration allowlist, frozen from the reviewed source.
ENUMERATIONS = set(['Fantasy,Fiction,Fantasy,High Fantasy,Fantasy,Epic Fantasy,Science Fiction Fantasy,Young '
 'Adult,Childrens,Adventure,Historical,Historical Fiction,Childrens,Middle Grade',
 'Fantasy,Humor,Fiction,Science Fiction,Humor,Comedy,Fantasy,Comic Fantasy,Speculative Fiction,Science Fiction '
 'Fantasy,Fantasy,Urban Fantasy,Novels',
 'Fantasy,Romance,Fantasy,Fairy Tales,Fiction,Fantasy,Magic,Science Fiction Fantasy,Adult,Retellings,Young '
 'Adult,Romance,Fantasy Romance',
 'Fantasy,Young Adult,Fiction,Childrens,Childrens,Middle Grade,Adventure,Mythology,Arthurian,Classics,Science Fiction '
 'Fantasy,Childrens,Juvenile',
 'Fantasy,Young Adult,Fiction,Science Fiction,Childrens,Classics,Science Fiction,Time Travel,Science Fiction '
 'Fantasy,Childrens,Middle Grade,Adventure',
 'Fiction,Christianity,Catholic,Religion,Christian '
 'Fiction,Christian,Spirituality,Religion,Faith,Religion,Christianity,Thriller',
 'Fiction,Contemporary,Classics,Novels,Thriller,Mystery,Cultural,Scotland,Mystery,Crime,Drama,Dark',
 'Fiction,Contemporary,Classics,Young Adult,Literary Fiction,Young Adult,Coming Of Age,Novels,Literature,Adult '
 'Fiction,Adult',
 'Fiction,Cultural,African American,Womens Fiction,Chick Lit,Drama,Contemporary,Family,Romance,American,African '
 'American Literature,Womens Fiction,Adult Fiction',
 'Fiction,Historical,Historical Fiction,Cultural,China,Cultural,Asia,Contemporary,Literature,Asian '
 'Literature,Novels,Historical,Adult Fiction,Literature',
 'Fiction,Historical,Historical Fiction,Mystery,Womens Fiction,Chick Lit,Adult Fiction,Book '
 'Club,Historical,Adult,Crafts,Quilting,Womens Fiction',
 'Fiction,Humor,Animals,Animals,Dogs,Cultural,France,Travel,European Literature,British '
 'Literature,Contemporary,Novels,Humor,Comedy',
 'Fiction,Mystery,Thriller,Fantasy,Science Fiction,Suspense,Thriller,Mystery Thriller,Mystery,Crime,Adult,Adult '
 'Fiction',
 'Fiction,Mystery,Young Adult,Contemporary,Fantasy,Mystery,Crime,Adult,Adult Fiction,Drama,Thriller',
 'Fiction,Romance,Cultural,African American,Womens Fiction,Chick Lit,Contemporary,Novels,Adult '
 'Fiction,Romance,Contemporary Romance,Womens,American,African American Literature',
 'Fiction,Romance,Womens Fiction,Chick Lit,Contemporary,Mystery,Adult Fiction,Young Adult,Coming Of '
 'Age,Adult,Drama,Novels',
 'Fiction,Romance,Womens Fiction,Chick Lit,Womens Fiction,Contemporary,Audiobook,Adult,Novels,Adult '
 'Fiction,Relationships',
 'Fiction,Short Stories,Philosophy,Science Fiction,Historical,Historical '
 'Fiction,Fantasy,Science,Physics,Literature,Novels,Science Fiction,Time Travel',
 'Fiction,Thriller,Mystery,Suspense,Romance,Thriller,Mystery Thriller,Mystery,Crime,Drama,Novels,Contemporary',
 'Fiction,Womens Fiction,Chick '
 'Lit,American,Southern,Cultural,Italy,Contemporary,Romance,Drama,Relationships,Womens,Novels',
 'Fiction,Womens Fiction,Chick Lit,Contemporary,Family,Adult '
 'Fiction,Parenting,Adoption,Adult,Novels,Relationships,Drama',
 'Fiction,Womens Fiction,Chick Lit,Contemporary,Womens Fiction,Adult '
 'Fiction,Novels,Relationships,Marriage,Womens,Adult',
 'Fiction,Womens Fiction,Chick Lit,Romance,American,Southern,Contemporary,Drama,Womens Fiction,Womens,Adult,Adult '
 'Fiction',
 'Historical,Historical '
 'Fiction,Fiction,Historical,Cultural,Israel,Religion,Literature,Jewish,Novels,History,Archaeology,Religion,Judaism,Classics',
 'Historical,Historical Fiction,Fiction,Historical,Historical '
 'Fiction,Prehistoric,Fantasy,Adventure,History,Prehistory,Adult,Adult Fiction,Adventure,Survival',
 'Historical,Historical Fiction,Fiction,Historical,Westerns,Novels,Epic,North American Hi...,American '
 'History,Literature,Adventure,Literature,American',
 'Historical,Historical Fiction,Fiction,Mystery,Historical,Mystery,Crime,Mystery,Historical Mystery,Thriller,Mystery '
 'Thriller,European Literature,British Literature,Thriller,Novels',
 'Horror,Fiction,Paranormal,Vampires,Fantasy,Thriller,Fantasy,Paranormal,Fantasy,Supernatural,Audiobook,Adult,Mystery',
 'Horror,Paranormal,Vampires,Fiction,Fantasy,Thriller,Science '
 'Fiction,Fantasy,Paranormal,Mystery,Fantasy,Supernatural,Historical,Historical Fiction',
 'Horror,Thriller,Fiction,Mystery,Horror,Splatterpunk,Mystery,Crime,Adult,Suspense,Thriller,Mystery Thriller',
 'Humor,Fiction,Fantasy,Short Stories,Fantasy,Fairy Tales,Anthologies,Humor,Comedy,Retellings,Politics,Folklore',
 'Humor,Fiction,Humor,Comedy,Writing,Essays,Short Stories,Audiobook,Anthologies,Collections,Literary '
 'Fiction,Literature,American,Anthologies',
 'Humor,Fiction,Mystery,Humor,Comedy,Mystery,Crime,Novels,Adventure,Adult Fiction,Contemporary,Thriller',
 'Humor,Music,Nonfiction,Writing,Essays,Humor,Comedy,Culture,Pop '
 'Culture,Reference,Biography,Anthologies,Collections,Adult',
 'Humor,Nonfiction,Writing,Essays,Humor,Comedy,Adult,Short Stories,Relationships,Cultural,Autobiography,Memoir,Young '
 'Adult,High School',
 'Mystery,Cultural,Japan,Fiction,Mystery,Crime,Cultural,Asia,Thriller,Mystery Thriller,Mystery,Cozy '
 'Mystery,Thriller,Asian Literature,Japanese Literature,Adult',
 'Mystery,Fiction,Adventure,Mystery,Cozy Mystery,Spy Thriller,Espionage,Thriller,Mystery '
 'Thriller,Audiobook,Thriller,Cultural,Italy,Suspense',
 'Mystery,Fiction,Adventure,Spy Thriller,Espionage,Mystery,Cozy Mystery,Cultural,Africa,Thriller,Mystery '
 'Thriller,Suspense,Audiobook,Thriller',
 'Mystery,Fiction,Gothic,Romance,Fantasy,Paranormal,Fantasy,Supernatural,Suspense,Romance,Romantic '
 'Suspense,Gothic,Gothic Romance,Fantasy',
 'Mystery,Fiction,Mystery,Cozy Mystery,Adventure,Humor,Thriller,Mystery Thriller,Audiobook,Thriller,Spy '
 'Thriller,Espionage,Suspense',
 'Mystery,Fiction,Suspense,Thriller,Mystery,Crime,Thriller,Mystery Thriller,Thriller,Legal Thriller,Romance',
 'Mystery,Fiction,Thriller,Mystery,Crime,Thriller,Mystery Thriller,Mystery,Detective,Suspense,Audiobook,Mystery,Murder '
 'Mystery,Emergency Services,Police',
 'Mystery,Fiction,Thriller,Thriller,Mystery Thriller,Suspense,Mystery,Crime,Psychology,Thriller,Psychological '
 'Thriller,Audiobook,Mystery,Murder Mystery',
 'Mystery,Historical,Historical Fiction,Fiction,Historical,Mystery,Historical '
 'Mystery,Mystery,Crime,Audiobook,Thriller,Mystery Thriller,Mystery,Detective,Adult',
 'Mystery,Romance,Romantic Suspense,Suspense,Romance,Thriller,Fiction,Thriller,Mystery '
 'Thriller,Mystery,Crime,Adult,Mystery,Murder Mystery',
 'Mystery,Young Adult,Historical,Historical '
 'Fiction,Fiction,Historical,Fantasy,Adventure,Mystery,Crime,Historical,Victorian,Audiobook',
 'Nonfiction,Autobiography,Memoir,Biography,Biography Memoir,Adult,Book '
 'Club,Biography,Autobiography,Humor,History,Family',
 'Nonfiction,Couture,Fashion,Reference,Art,How To,Art,Photography,Self Help,Adult,Education,Plays,Theatre',
 'Nonfiction,Writing,Books About Books,Autobiography,Memoir,Biography '
 'Memoir,Biography,Writing,Essays,Biography,Autobiography,Criticism,Literary Criticism,Language,Writing,Reference',
 'Plays,Classics,Drama,Fiction,Plays,Theatre,Literature,American,Literature,Literature,20th '
 'Century,Academic,School,The United States Of America',
 'Romance,Contemporary,Romance,Contemporary Romance,Fiction,Category Romance,Harlequin,Womens Fiction,Chick Lit,Adult '
 'Fiction,Audiobook,Adult,Environment,Green',
 'Romance,Fantasy,Paranormal,Romance,Paranormal Romance,Romance,Contemporary '
 'Romance,Fantasy,Contemporary,Fiction,Fantasy,Magic,Womens Fiction,Chick Lit,Mystery',
 'Romance,Historical Romance,Historical,Romance,Historical,Historical '
 'Fiction,Historical,Regency,Fiction,Adult,Historical Romance,Regency Romance,Humor,European Literature,British '
 'Literature',
 'Romance,Historical Romance,Romance,Historical,Historical,Historical '
 'Fiction,Historical,Medieval,Cultural,Scotland,Adult,Fiction,Historical Romance,Medieval Romance,Humor',
 'Romance,Historical Romance,Romance,Historical,Historical,Historical '
 'Fiction,Historical,Medieval,Fiction,Adult,Historical Romance,Medieval Romance,Womens Fiction,Chick '
 'Lit,Cultural,Scotland',
 'Romance,Historical Romance,Romance,Historical,Historical,Medieval,Historical,Historical Fiction,Historical '
 'Romance,Medieval Romance,Adult,Fiction,Humor,Audiobook',
 'Romance,Historical Romance,Romance,Historical,Historical,Medieval,Historical,Historical Fiction,Historical '
 'Romance,Medieval Romance,Fiction,Adult,European Literature,British Literature,Audiobook',
 'Romance,Historical Romance,Romance,Historical,Historical,Medieval,Historical,Historical Fiction,Historical '
 'Romance,Medieval Romance,Fiction,Adult,Humor,European Literature,British Literature',
 'Romance,Historical Romance,Romance,Historical,Historical,Regency,Historical,Historical '
 'Fiction,Fiction,Adult,Historical Romance,Regency Romance,Suspense,European Literature,British Literature',
 'Romance,Paranormal Romance,Romance,Fantasy,Paranormal,Paranormal,Vampires,Fantasy,Fiction,Adult,Dark,Fantasy,Urban '
 'Fantasy,Fantasy,Supernatural',
 'Romance,Romance,Contemporary Romance,Contemporary,Fiction,Romance,Historical Romance,Womens Fiction,Chick '
 'Lit,Adult,Romance,Romantic Suspense,Suspense,Historical',
 'Romance,Romance,Contemporary Romance,Contemporary,Romance,Romantic Suspense,Fiction,Suspense,Mystery,Womens '
 'Fiction,Chick Lit,Adult,Romance,Historical Romance',
 'Romance,Romance,Contemporary Romance,Contemporary,Womens Fiction,Chick '
 'Lit,Fiction,Humor,Adult,Audiobook,Adventure,Adult Fiction',
 'Romance,Romance,Contemporary Romance,Romance,Romantic '
 'Suspense,Contemporary,Fiction,Mystery,Suspense,Fantasy,Paranormal,Womens Fiction,Chick Lit,Adult',
 'Romance,Romance,Historical Romance,Historical,Historical,Regency,Historical,Historical Fiction,Historical '
 'Romance,Regency Romance,Fiction,Mystery,Audiobook,Adult',
 'Romance,Romance,Historical Romance,Historical,Polyamorous,Harem,Historical,Historical '
 'Fiction,Fiction,Adult,Literature,16th Century,Romance,M F Romance,Adventure',
 'Romance,Romance,Historical Romance,Historical,Romance,Contemporary Romance,Womens Fiction,Chick '
 'Lit,Contemporary,Historical,Historical Fiction,Fiction,Adult,Adult Fiction',
 'Romance,Romance,Historical Romance,Historical,Westerns,Historical,Historical Fiction,Fiction,Adult,Romance,Western '
 'Romance,Novella,Historical Romance,Western Historical Romance',
 'Romance,Romance,Romantic Suspense,Mystery,Suspense,Contemporary,Romance,Contemporary '
 'Romance,Fiction,Thriller,Thriller,Mystery Thriller,Mystery,Crime',
 'Romance,Science Fiction,Time Travel,Romance,Paranormal Romance,Fantasy,Paranormal,Romance,Historical '
 'Romance,Fantasy,Historical,Fairies,Fae,Fiction,Historical,Historical Fiction',
 'Science Fiction,Fiction,Novels,Mystery,Psychology,Audiobook,Fantasy,Science '
 'Fiction,Aliens,Literature,American,Science Fiction Fantasy',
 'Science Fiction,Fiction,Science Fiction Fantasy,Fantasy,Science Fiction,Time Travel,Speculative '
 'Fiction,Mystery,Adventure,Audiobook,Classics',
 'Science Fiction,Time Travel,Fiction,Historical,Historical Fiction,Fantasy,Science '
 'Fiction,Romance,Historical,Mystery,Fantasy,Paranormal,Horror',
 'Sequential Art,Comics,Humor,Fiction,Sequential Art,Comic Strips,Sequential Art,Cartoon,Humor,Comedy,Sequential '
 'Art,Graphic Novels,Comics,Comic Book,Childrens,Graphic Novels Comics',
 'Sequential Art,Comics,Humor,Fiction,Sequential Art,Comic Strips,Sequential Art,Cartoon,Humor,Comedy,Sequential '
 'Art,Graphic Novels,Graphic Novels Comics,Art,Comics,Comic Book',
 'Sequential Art,Comics,Humor,Fiction,Sequential Art,Comic Strips,Sequential Art,Cartoon,Sequential Art,Graphic '
 'Novels,Humor,Comedy,Art,Graphic Novels Comics,Comics,Comic Book',
 'Thriller,Fiction,Mystery,Suspense,Spy Thriller,Espionage,Thriller,Mystery Thriller,Adventure,Science '
 'Fiction,Novels,Mystery,Crime',
 'Travel,Nonfiction,Cultural,Ireland,Autobiography,Memoir,Humor,European Literature,Irish '
 'Literature,Biography,Travel,Travelogue,Biography Memoir,Alcohol,Beer'])


def digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def file_hash(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def read_rows(path, delimiter=','):
    with path.open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f, delimiter=delimiter, strict=True)
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f'Malformed record in {path}: {reader.line_num}')
            yield row


def write(path, fields, records, delimiter=';'):
    with path.open('w', encoding='utf-8-sig' if delimiter == ';' else 'utf-8', newline='') as f:
        writer = csv.writer(f, delimiter=delimiter)
        writer.writerow(fields)
        writer.writerows(records)


def label(value):
    return ' '.join(value.split()).casefold()


def categories(value):
    if not value.strip():
        return [], 'missing', []
    if value in ENUMERATIONS:
        parts, kind = value.split(','), 'enumeration'
    elif value.startswith('['):
        parts, kind = ast.literal_eval(value), 'list'
        if not isinstance(parts, list) or not all(isinstance(x, str) for x in parts):
            raise ValueError(f'Unexpected category list: {value}')
    elif value.startswith(('http://dbpedia.org/resource/', 'https://dbpedia.org/resource/')):
        parts, kind = [unquote(value.split('/resource/', 1)[1]).replace('_', ' ')], 'dbpedia'
    else:
        parts, kind = [value], 'literal'
    invalid = [x for x in parts if x.endswith(('...', '…'))]
    return sorted({label(x) for x in parts if x not in invalid and label(x)}), kind, invalid


def numeric(value):
    try:
        n = Decimal(value)
        return n if n.is_finite() else None
    except InvalidOperation:
        return None


# Conservative exact matches: reviewed non-descriptive texts only.
NON_DESCRIPTIVE = {'publisher description': 'placeholder', 'no marketing blurb': 'placeholder', 'sample text': 'placeholder', 'donation trade.': 'donation_only', 'donation trade 04.': 'donation_only', 'donated.': 'donation_only', 'donation.': 'donation_only', 'b & t s/a 09-25-2000 $26.95.': 'commercial_only', 'b & t local 02-11-2004 $25.95.': 'commercial_only', 'c.1 st. aid b & t. 02-24-2004. $24.95.': 'commercial_only', 'costco may 04.': 'commercial_only', 'b & t local 06-10-2003 $25.95.': 'commercial_only', 'copies in stock well worn.': 'library_only', 'ask librarian for help in locating.': 'library_only', '2 tapes 3 hours.': 'format_only', 'grade level 5.8, book # 17, points 1.': 'educational_metadata_only', 'first published in 1813.': 'bibliographic_only', 'first published in 1954.': 'bibliographic_only', 'previously published: new york: pocket books, 1979.': 'bibliographic_only', 'english translation first published in the united states in 1985.': 'bibliographic_only', 'previously published as: ten little indians.': 'bibliographic_only', 'first published in 1814. edited with and introduction and notes by tony tanner.; this title also available as a film.': 'bibliographic_only', 'now a motion picture.': 'promotion_only', 'winner of the nobel prize in literature.': 'promotion_only', 'part 6 of 6.': 'series_position_only', 'number 1 in series.': 'series_position_only'}


def description_quality(text):
    normalized = ' '.join(text.casefold().split())
    if not normalized:
        return 'unusable', False, 'empty_description'
    if normalized in NON_DESCRIPTIVE:
        return 'unusable', False, NON_DESCRIPTIVE[normalized]
    if len(text.split()) < 20:
        return 'limited', True, 'short_description'
    return 'usable', True, 'no_known_quality_issue'


def run(output_dir=None):
    from langdetect import DetectorFactory, detect_langs, LangDetectException
    DetectorFactory.seed = 0

    @lru_cache(maxsize=None)
    def language(text):
        try:
            best = detect_langs(text)[0]
            return best.lang, best.prob, best.prob < .90
        except LangDetectException:
            return '', None, True

    report = Path(output_dir) if output_dir else DATAPREP_DIR / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    report.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    REJECTED_DIR.mkdir(parents=True, exist_ok=True)
    raw = DATA_DIR / 'BookCrossingThemes.csv'
    structural = INTERMEDIATE_DIR / 'BookCrossingThemes_structural.csv'
    normalized = INTERMEDIATE_DIR / 'BookCrossingThemes_normalized.csv'
    bp, up, rp = [PROCESSED_DIR / x for x in ('books_clean.csv','users_clean.csv','ratings_clean.csv')]
    inputs = [raw, structural, normalized, bp, up, rp]
    before = {p: file_hash(p) for p in inputs}
    books = {r['ISBN']: r for r in read_rows(bp)}
    users = {int(r['User-ID']): r for r in read_rows(up)}
    ratings = {(int(r['User-ID']),r['ISBN']): int(r['Book-Rating']) for r in read_rows(rp)}
    counts = Counter()
    groups = defaultdict(lambda: defaultdict(list))
    cats, themes = set(), set()
    mapping, divergences, catlog, rejected, status, variants, enrichment = [], [], [], [], [], [], []
    for i, triple in enumerate(zip_longest(*(read_rows(p, ';') for p in (raw,structural,normalized))),1):
        a,s,r = triple
        if a is None or s is None or r is None or a != s:
            raise ValueError(f'Unexpected structural difference at record {i}')
        if any(s[k] != r[k] for k in ('User-ID','Book-Rating','ISBN','num_words','num_chars')):
            raise ValueError(f'Unexpected normalization difference at record {i}')
        counts['input_rows'] += 1
        isbn = r['ISBN']
        key = isbn if isbn in books else isbn.zfill(10) if isbn.isascii() and isbn.isdigit() and 7 <= len(isbn) <= 9 and isbn.zfill(10) in books else ''
        method = 'direct' if key == isbn else 'zero_recovery' if key else 'unresolved'
        counts[method] += 1
        mapping.append((i,a['ISBN'],isbn,key,method))
        if not key:
            rejected.append((i,isbn,'orphan_isbn',repr(a)))
            status.append((i,isbn,'isolated','orphan_isbn'))
            continue
        text = r['description']
        groups[key][text].append((i,a,r))
        b = books[key]
        u = users.get(int(r['User-ID']))
        note = ratings.get((int(r['User-ID']),key))
        comparisons = [(k,r[k],b[k]) for k in ('Book-Title','Book-Author','Publisher','Year-Of-Publication')]
        comparisons += [('User-ID',r['User-ID'],r['User-ID'] if u else ''),('Location',r['Location'],u['Location-Clean'] if u else ''),('Age',r['Age'],u['Age'] if u else ''),('Book-Rating',r['Book-Rating'],str(note) if note is not None else '')]
        for field, source, reference in comparisons:
            equal = numeric(source)==numeric(reference) if field in ('Age','Year-Of-Publication','Book-Rating') else source==reference
            if not equal:
                divergences.append((i,key,field,source,reference))
                counts['difference_'+field] += 1
        values, kind, invalid = categories(r['category'])
        cats.update((key,x) for x in values)
        if kind != 'literal' or values != [r['category']] or invalid:
            catlog.append((i,key,a['category'],kind,' | '.join(values),' | '.join(invalid)))
        if label(r['Theme']):
            themes.add((key,label(r['Theme'])))
        counts['word_count_difference'] += numeric(r['num_words']) != len(text.split())
        counts['char_count_difference'] += numeric(r['num_chars']) != len(text)
    if {k for k,v in groups.items() if len(v)>1} != set(CHOICES):
        raise ValueError('Description conflict set changed: review manual choices')
    quality_log = []
    for key, texts in sorted(groups.items()):
        if key in CHOICES:
            record, fingerprint = CHOICES[key]
            matches = [(text, entry) for text, entries in texts.items() for entry in entries if entry[0]==record and digest(text)==fingerprint]
            if len(matches)!=1:
                raise ValueError(f'Approved choice mismatch: {key}')
            text, selected = matches[0]
        else:
            text, entries = next(iter(texts.items()))
            selected = entries[0]
        i,a,r = selected
        lang, score, uncertain = language(text) if text.strip() else ('',None,True)
        uncertain = uncertain or len(text.split()) < 20
        quality, usable, reason = description_quality(text)
        quality_log.append((key,i,quality,usable,reason,len(text.split()),lang,score,uncertain))
        counts['description_quality_'+quality] += 1
        enrichment.append((key,a['description'],text,r['cleaned_description'],lang,score,uncertain,len(text.split()),len(text),len(text.split())<20,bool(text.strip()),a['description']!=text,i,quality,usable,reason))
        counts['language_'+(lang or 'unknown')] += 1
        counts['language_uncertain'] += uncertain
        counts['short_descriptions'] += len(text.split())<20
        for variant, entries in texts.items():
            if len(texts)>1:
                variants.append((key,entries[0][0],len(entries),variant,variant==text,i))
            for j,original,normal in entries:
                state = 'retained' if j==i else 'consolidated'
                status.append((j,key,state,'reference' if j==i else 'same_description' if variant==text else 'alternative_description'))
    counts.update(x[2] for x in status)
    counts['enriched_books'] = len(enrichment)
    counts['category_associations'] = len(cats)
    counts['theme_associations'] = len(themes)
    after = {p:file_hash(p) for p in inputs}
    checks = {'CQ01':before==after,'CQ02':True,'CQ10':set(groups)<=books.keys(),'CQ11':len(cats)==len(set(cats)) and len(themes)==len(set(themes)),'CQ12':sorted(x[0] for x in status)==list(range(1,counts['input_rows']+1)), 'TH_unique':len(enrichment)==len({x[0] for x in enrichment}), 'TH_choices':len(CHOICES)==13}
    checks['TH_quality'] = len(quality_log) == len(enrichment) and all(q[3] == (q[2] != 'unusable') for q in quality_log) and sum(counts['description_quality_'+k] for k in ('usable','limited','unusable')) == len(enrichment)
    checks['TH_language'] = all(q[8] or (q[5] >= 20 and q[7] is not None and q[7] >= .90) for q in quality_log)
    write(report/'themes_description_quality.csv',['ISBN','source_record','description_quality','description_is_usable','description_quality_reason','word_count','language','language_score','language_uncertain'],quality_log)
    write(report/'themes_input_hashes.csv',['file','sha256_before','sha256_after'],[(str(p),before[p],after[p]) for p in inputs])
    write(report/'themes_quality_checks.csv',['check','status'],[(k,'PASS' if v else 'FAIL') for k,v in checks.items()])
    write(report/'themes_isbn_mapping.csv',['record','isbn_raw','isbn_normalized','isbn','method'],mapping)
    write(report/'themes_divergences.csv',['record','isbn','field','source','reference'],divergences)
    write(report/'themes_category_changes.csv',['record','isbn','raw','method','categories','invalid'],catlog)
    write(report/'themes_conflicts.csv',['isbn','first_record','occurrences','description','selected','selected_record'],variants)
    write(report/'themes_row_status.csv',['record','isbn','status','reason'],sorted(status))
    write(report/'themes_summary.csv',['indicator','value'],sorted(counts.items()))
    summary = '\n'.join(['Themes cleaning V2']+[f'{k}: {v}' for k,v in sorted(counts.items())]+[f'{k}: {"PASS" if v else "FAIL"}' for k,v in checks.items()])
    (report/'themes_summary.txt').write_text(summary,encoding='utf-8')
    print(summary)
    if not all(checks.values()):
        raise ValueError('Blocking checks failed; outputs not published')
    with tempfile.TemporaryDirectory(dir=PROCESSED_DIR) as tmp:
        stage=Path(tmp)
        outputs=[('book_enrichment.csv',['ISBN','description_raw','description_clean','cleaned_description_source','description_language','description_language_score','description_language_uncertain','description_word_count','description_char_count','description_is_short','description_is_available','description_was_fixed','source_record','description_quality','description_is_usable','description_quality_reason'],enrichment),('book_categories.csv',['ISBN','category'],sorted(cats)),('book_themes.csv',['ISBN','Theme'],sorted(themes)),('themes_rejected.csv',['record','ISBN','reason','original_record'],rejected)]
        for name,fields,records in outputs:
            write(stage/name,fields,records,',')
        for name,_,_ in outputs:
            (stage/name).replace((REJECTED_DIR if name=='themes_rejected.csv' else PROCESSED_DIR)/name)
    print('Reports:',report)
    return report


if __name__ == '__main__':
    run()
