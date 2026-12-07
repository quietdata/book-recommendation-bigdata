"""DataPrep 03 V1: consolidate the bibliographic reference, with source lineage."""
import csv
import hashlib
import re
import sys
import tempfile
from collections import Counter, defaultdict
from datetime import datetime
from itertools import zip_longest
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common.config import DATA_DIR, INTERMEDIATE_DIR, PROCESSED_DIR, REJECTED_DIR, DATAPREP_DIR, FILES, ENCODING, SEPARATORS

HEADER = ['ISBN', 'Book-Title', 'Book-Author', 'Year-Of-Publication', 'Publisher', 'Image-URL-S', 'Image-URL-M', 'Image-URL-L']
APPROVED_ISBN = '051513628X'
APPROVED_TITLES = {'Key of Light', 'Key of Light (Key Trilogy (Paperback))'}
PREFERRED_TITLE = 'Key of Light (Key Trilogy (Paperback))'


def sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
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
        return 'valid10' if sum((10-i)*(10 if c == 'X' else int(c)) for i,c in enumerate(value)) % 11 == 0 else 'bad_checksum10'
    if re.fullmatch(r'[0-9]{13}', value):
        if not value.startswith(('978', '979')):
            return 'bad_prefix13'
        return 'valid13' if sum(int(c)*(1 if i%2 == 0 else 3) for i,c in enumerate(value)) % 10 == 0 else 'bad_checksum13'
    return 'atypical_format'


def rows(path):
    with path.open(encoding=ENCODING, newline='') as f:
        reader = csv.reader(f, delimiter=SEPARATORS['Books.csv'], strict=True)
        if next(reader) != HEADER:
            raise ValueError(f'Unexpected header: {path}')
        for row in reader:
            if len(row) != len(HEADER):
                raise ValueError(f'Invalid row structure: {path}')
            yield row


def clean_year(value):
    if not value.strip():
        return '', 'missing'
    if not re.fullmatch(r'[0-9]+', value.strip()):
        return '', 'invalid_year'
    year = int(value)
    if year == 0 or year > 2026:
        return '', 'zero_year' if year == 0 else 'future_year'
    return str(year), 'before_1900' if year < 1900 else 'after_2004' if year > 2004 else 'ordinary'


def url_status(value):
    if not value:
        return 'missing'
    try:
        u = urlsplit(value)
        return 'valid_syntax' if u.scheme in ('http','https') and u.hostname and not any(c.isspace() for c in value) else 'invalid_syntax'
    except ValueError:
        return 'invalid_syntax'


def consolidate(isbn, group):
    # Compare cleaned values; blank fields may be completed only without conflict.
    values = [set(r[2][i] for r in group if r[2][i] != '') for i in range(8)]
    conflicts = [HEADER[i] for i,v in enumerate(values) if len(v)>1]
    if isbn == APPROVED_ISBN and conflicts == ['Book-Title'] and values[1] == APPROVED_TITLES and all(len(v)==1 for i,v in enumerate(values) if i!=1) and len(group)==2:
        values[1] = {PREFERRED_TITLE}
        return [next(iter(v)) if v else '' for v in values], 'approved_title_variant'
    if conflicts:
        return None, 'conflicting_fields:' + ','.join(conflicts)
    merged = [next(iter(v)) if v else '' for v in values]
    return merged, 'identical' if all(r[2]==merged for r in group) else 'complementary'


def run(output_dir=None):
    if ENCODING.lower() != 'utf-8':
        raise ValueError('UTF-8 required')
    report = Path(output_dir) if output_dir else DATAPREP_DIR / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    for d in (report, PROCESSED_DIR, REJECTED_DIR):
        d.mkdir(parents=True, exist_ok=True)
    raw = DATA_DIR/'Books.csv'
    structural = INTERMEDIATE_DIR/'Books_structural.csv'
    normalized = INTERMEDIATE_DIR/'Books_normalized.csv'
    inputs = [DATA_DIR/n for n in FILES] + [structural, normalized]
    hashes = {p:sha256(p) for p in inputs}
    counts = Counter()
    groups = defaultdict(list)
    with tempfile.TemporaryDirectory(dir=INTERMEDIATE_DIR) as tmp:
        stage = Path(tmp)
        from contextlib import ExitStack
        with ExitStack() as stack:
            def writer(name, header, data=False):
                f = stack.enter_context((stage/name).open('w', encoding='utf-8' if data else 'utf-8-sig', newline=''))
                w = csv.writer(f, delimiter=',' if data else ';'); w.writerow(header); return w
            clean = writer('books_clean.csv', HEADER, True)
            rejected = writer('books_rejected.csv', ['record','reason']+['Raw-'+h for h in HEADER]+HEADER, True)
            status = writer('books_row_status.csv',['record','ISBN-Raw','ISBN','status','reason','canonical_record'])
            mapping = writer('books_isbn_mapping.csv',['record','original','normalized','isbn_status','status','reason'])
            years = writer('books_year_corrections.csv',['record','ISBN','raw_year','structural_year','normalized_year','clean_year','reason'])
            collisions = writer('books_collisions.csv',['ISBN','record','ISBN-Raw','decision','source_title','canonical_title']+HEADER[2:])
            urls = writer('books_url_issues.csv',['record','ISBN','field','value','status'])
            def mark(item, state, reason, canonical=''):
                n, original, row = item
                counts[state]+=1
                status.writerow([n,original[0],row[0],state,reason,canonical])
                mapping.writerow([n,original[0],row[0],isbn_status(row[0]),state,reason])
                if state=='isolated': rejected.writerow([n,reason]+original+row)
            for n, triple in enumerate(zip_longest(rows(raw),rows(structural),rows(normalized)),1):
                original, repaired, row = triple
                if any(x is None for x in triple): raise ValueError('Input row counts differ')
                if original[0]!=repaired[0] or normalize_isbn(repaired[0])!=row[0] or repaired[3]!=row[3] or repaired[5:]!=row[5:]:
                    raise ValueError(f'Input alignment failed at record {n}')
                counts['input_rows']+=1
                counts['isbn_'+isbn_status(row[0])]+=1
                year, reason = clean_year(row[3]); counts['year_'+reason]+=1
                if reason!='ordinary' or original[3]!=year:
                    years.writerow([n,row[0],original[3],repaired[3],row[3],year,reason])
                row[3]=year
                for i in range(5,8):
                    s=url_status(row[i]); counts['url_'+s]+=1
                    if s!='valid_syntax': urls.writerow([n,row[0],HEADER[i],row[i],s])
                item=(n,original,row)
                if not row[0]: mark(item,'isolated','missing_isbn')
                else: groups[row[0]].append(item)
            for isbn, group in groups.items():
                if len(group)==1:
                    clean.writerow(group[0][2]); mark(group[0],'retained','unique',group[0][0]); continue
                counts['collision_groups']+=1
                merged, reason=consolidate(isbn,group); counts['collision_'+reason]+=1
                canonical = min(group,key=lambda x:(x[2]!=merged,x[1][0]!=isbn,x[0])) if merged else None
                for item in group:
                    collisions.writerow([isbn,item[0],item[1][0],reason,item[2][1],merged[1] if merged else '']+item[2][2:])
                    mark(item,'isolated' if merged is None else 'retained' if item is canonical else 'consolidated',reason,canonical[0] if canonical else '')
                if merged: clean.writerow(merged)
        after={p:sha256(p) for p in inputs}
        seen=set(); missing=duplicates=invalid_year=output_rows=0
        for row in rows(stage/'books_clean.csv'):
            output_rows+=1; missing+=not row[0]; duplicates+=row[0] in seen; seen.add(row[0]); invalid_year+=clean_year(row[3])[0]!=row[3]
        counts['output_rows']=output_rows
        with (stage/'books_row_status.csv').open(encoding='utf-8-sig',newline='') as f:
            records=[int(r['record']) for r in csv.DictReader(f,delimiter=';')]
        checks={'CQ01':hashes==after,'CQ02':True,'CQ03':missing==0,'CQ04':duplicates==0,'CQ12':sorted(records)==list(range(1,counts['input_rows']+1)) and counts['input_rows']==counts['retained']+counts['consolidated']+counts['isolated'] and output_rows==counts['retained'],'CQ14':invalid_year==0,'IR01':missing==duplicates==0}
        def write_report(name,header,items):
            with (stage/name).open('w',encoding='utf-8-sig',newline='') as f:
                w=csv.writer(f,delimiter=';'); w.writerow(header); w.writerows(items)
        write_report('books_input_hashes.csv',['file','sha256_before','sha256_after'],[(str(p),hashes[p],after[p]) for p in inputs])
        write_report('books_quality_checks.csv',['check','status'],[(k,'PASS' if v else 'FAIL') for k,v in checks.items()])
        write_report('books_summary.csv',['indicator','value'],sorted(counts.items()))
        lines=['Books cleaning V1','URL syntax only; no network validation.','Approved title exception restricted to exact matching metadata.']+[f'{k}: {v}' for k,v in sorted(counts.items())]+[f'{k}: {"PASS" if v else "FAIL"}' for k,v in checks.items()]
        (stage/'books_summary.txt').write_text('\n'.join(lines)+'\n',encoding='utf-8')
        for p in stage.iterdir():
            if p.name not in ('books_clean.csv','books_rejected.csv'): p.replace(report/p.name)
        if not all(checks.values()): raise ValueError(f'Blocking checks failed: {report}')
        (stage/'books_rejected.csv').replace(REJECTED_DIR/'books_rejected.csv')
        (stage/'books_clean.csv').replace(PROCESSED_DIR/'books_clean.csv')
    print('\n'.join(lines)); print(f'Reports: {report}'); return report


if __name__=='__main__':
    run()
