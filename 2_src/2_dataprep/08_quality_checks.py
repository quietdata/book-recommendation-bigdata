"""Global DataPrep quality gate V2. Read-only data; reports are written separately."""
import csv
import hashlib
import re
import sys
from collections import Counter
from decimal import Decimal, InvalidOperation
from itertools import zip_longest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common.config import DATA_DIR, INTERMEDIATE_DIR, PROCESSED_DIR, DATAPREP_DIR, AUDIT_DIR, SEPARATORS

SOURCES = {'Books.csv': ('books', 'books_clean.csv', 'ISBN-Raw', 'ISBN'),
           'Users.csv': ('users', 'users_clean.csv', 'User-ID-Raw', 'User-ID'),
           'Ratings.csv': ('ratings', 'ratings_clean.csv', 'ISBN-Raw', 'ISBN'),
           'BookCrossingThemes.csv': ('themes', 'book_enrichment.csv', None, 'ISBN')}
OUTPUTS = [v[1] for v in SOURCES.values()] + ['book_categories.csv', 'book_themes.csv', 'ratings_explicit.csv', 'ratings_implicit.csv']


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def rows(path, sep=';'):
    with path.open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f, delimiter=sep, strict=True)
        if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
            raise ValueError(f'Invalid header: {path}')
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f'Invalid row width: {path}, line {reader.line_num}')
            yield row


def isbn_status(s):
    if re.fullmatch(r'[0-9]{9}[0-9X]', s):
        return 'valid10' if sum((10-i)*(10 if c == 'X' else int(c)) for i,c in enumerate(s)) % 11 == 0 else 'bad_checksum10'
    if re.fullmatch(r'[0-9]{13}', s):
        if not s.startswith(('978','979')):
            return 'bad_prefix13'
        return 'valid13' if sum(int(c)*(1 if i%2 == 0 else 3) for i,c in enumerate(s)) % 10 == 0 else 'bad_checksum13'
    return 'atypical_format'


def run(output_dir=None, report_dirs=None, audit_dir=None):
    report = Path(output_dir) if output_dir else DATAPREP_DIR / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    report.mkdir(parents=True, exist_ok=True)
    if any((report/n).exists() for n in ('quality_checks.csv','quality_summary.txt')):
        raise FileExistsError(f'Quality output already exists: {report}')
    checks, metrics, provenance = [], [], []
    groups, report_hashes = {}, {}
    if report_dirs is not None:
        report_dirs = tuple(Path(p) for p in report_dirs)
    input_hashes = {}
    def write(name, header, data):
        with (report / name).open('w', encoding='utf-8-sig', newline='') as f:
            w = csv.writer(f, delimiter=';'); w.writerow(header); w.writerows(data)
    def check(code, ok, detail):
        checks.append((code, 'blocking', 'PASS' if ok else 'FAIL', detail))
    def info(code, detail):
        checks.append((code, 'vigilance', 'INFO', detail))
    def metric(group, key, value):
        metrics.append((group, key, value))
    def locate(name, root=DATAPREP_DIR):
        # Explicit directories are preferred; otherwise choose newest matching report.
        candidates = [Path(p)/name for p in report_dirs] if report_dirs is not None and root == DATAPREP_DIR else sorted(root.glob('*/'+name), reverse=True)
        if root == DATAPREP_DIR and (report/name).is_file():
            candidates.insert(0, report/name)
        if root == AUDIT_DIR:
            candidates = [(Path(audit_dir) if audit_dir is not None else AUDIT_DIR/'20261202_210702_178594')/name]
        group = name.split("_")[0] if root == DATAPREP_DIR else "audit"
        if group in groups:
            candidates = [groups[group] / name]
        for p in candidates:
            if p.is_file():
                groups[group] = p.parent
                if p not in report_hashes:
                    report_hashes[p] = digest(p)
                    provenance.append((name, str(p), report_hashes[p]))
                return p
        raise FileNotFoundError(name)
    try:
        raw = {n: DATA_DIR/n for n in SOURCES}
        final = {n: PROCESSED_DIR/n for n in OUTPUTS}
        before = {p: digest(p) for p in [*raw.values(), *final.values()]}
        structural = {r['file']:r for r in rows(locate('structural_summary.csv'))}
        check('CQ01', set(structural)==set(raw) and all(before[p]==structural[n]['sha256_before']==structural[n]['sha256_after'] for n,p in raw.items()), 'Raw SHA-256 against structural baseline')
        integrity = {r['check']:r for r in rows(locate('integrity_checks.csv'))}
        hashes = {r['file']:r for r in rows(locate('integrity_input_hashes.csv'))}
        hash_ok = set(hashes)==set(final) and all(before[p]==hashes[n]['sha256_before']==hashes[n]['sha256_after'] for n,p in final.items())
        required = ['STRUCTURE','IR01','IR02','IR03','IR04','IR05','IR06','IR07','IR11','IR12','IR13','ENRICHMENT_KEY','RATING_TYPE','DESCRIPTION_FLAG','HASH']
        check('INTEGRITY_GATE', hash_ok and all(integrity.get(k,{}).get('status')=='PASS' for k in required), 'All script 07 checks and output hashes')
        for code, keys in {'CQ02':['STRUCTURE'],'CQ03':['IR01'],'CQ04':['IR01'],'CQ05':['IR02'],'CQ06':['IR02'],'CQ07':['RATING_TYPE'],'CQ08':['IR03','IR04'],'CQ09':['IR11'],'CQ10':['IR05','IR13'],'CQ11':['IR06','IR07']}.items():
            check(code, hash_ok and all(integrity.get(k,{}).get('status')=='PASS' for k in keys), 'Verified script 07: '+','.join(keys))
        # Bind stage reports to the current input bytes and keep each stage together.
        stage_hashes_ok = True
        for stage in ('books', 'users', 'ratings', 'themes'):
            entries = list(rows(locate(stage+'_input_hashes.csv')))
            names = set()
            for entry in entries:
                parts = entry['file'].replace('\\','/').split('/')
                folder, name = parts[-2:]
                base = {'raw': DATA_DIR, 'intermediate': INTERMEDIATE_DIR, 'processed': PROCESSED_DIR}.get(folder)
                if base is None or (folder,name) in names:
                    stage_hashes_ok = False; continue
                names.add((folder,name))
                path = base/name
                if path.is_file():
                    current = input_hashes.setdefault(path, digest(path))
                    stage_hashes_ok &= current==entry['sha256_before']==entry['sha256_after']
                else:
                    stage_hashes_ok = False
            expected = {'books': {('raw',n) for n in raw}|{('intermediate','Books_structural.csv'),('intermediate','Books_normalized.csv')},
                        'users': {('raw',n) for n in raw}|{('intermediate','Users_normalized.csv'),('intermediate','Ratings_normalized.csv')},
                        'ratings': {('raw',n) for n in raw}|{('intermediate','Ratings_normalized.csv'),('processed','books_clean.csv'),('processed','users_clean.csv')},
                        'themes': {('raw','BookCrossingThemes.csv'),('intermediate','BookCrossingThemes_structural.csv'),('intermediate','BookCrossingThemes_normalized.csv'),('processed','books_clean.csv'),('processed','users_clean.csv'),('processed','ratings_clean.csv')}}[stage]
            stage_hashes_ok &= names == expected
        check('REPORT_INPUT_HASHES',stage_hashes_ok,'Stage input hashes against current raw, intermediate and processed data')
        counts, missing, keys = {}, [], {}
        active_users, active_books = set(), set()
        registered, active_geo, languages, quality, isbn_counts, kinds = (Counter() for _ in range(6))
        user_country = {}; bad_age=bad_year=early=late=short=uncertain=0
        for name,p in final.items():
            blanks=Counter(); count=0; keyset=set()
            for r in rows(p, ','):
                count+=1
                for k,v in r.items():
                    if not v.strip(): blanks[k]+=1
                    else: blanks[k]+=0
                if name=='books_clean.csv':
                    keyset.add(r['ISBN']); isbn_counts[isbn_status(r['ISBN'])]+=1
                    y=r['Year-Of-Publication']
                    if y:
                        if not y.isdecimal() or not 1<=int(y)<=2026: bad_year+=1
                        else: early+=int(y)<1900; late+=int(y)>2004
                elif name=='users_clean.csv':
                    keyset.add(r['User-ID']); c=r['Country'].strip() or '(unknown)'; registered[c]+=1; user_country[r['User-ID']]=c
                    a=r['Age']; bad_age+=bool(a) and (not a.isdecimal() or not 5<=int(a)<=100)
                elif name=='ratings_clean.csv':
                    active_users.add(r['User-ID']); active_books.add(r['ISBN']); kinds[r['Rating-Type']]+=1
                    keyset.add((r['User-ID'],r['ISBN'],r['Book-Rating'],r['Rating-Type']))
                elif name=='book_enrichment.csv':
                    keyset.add(r['ISBN']); languages[r['description_language']]+=1; quality[r['description_quality']]+=1
                    short+=r['description_is_short'].lower()=='true'; uncertain+=r['description_language_uncertain'].lower()=='true'
            counts[name]=count; keys[name]=keyset
            missing.extend((name,k,v,count,round(100*v/count,6) if count else 0) for k,v in sorted(blanks.items()))
        check('CQ13',bad_age==0,f'Invalid ages: {bad_age}'); check('CQ14',bad_year==0,f'Invalid years: {bad_year}')
        trace_errors=Counter(); unresolved=Counter(); rating_conflict_expected={}; year_states=Counter()
        conflict_rows=list(rows(locate('ratings_conflicts.csv')))
        conflict_pairs={(r['User-ID'],r['ISBN-Canonical']) for r in conflict_rows}
        conflict_actual={}
        conservation=[]; raw_books=set(); raw_rated=set(); raw_users=set(); raw_active=set(); all_ok=True
        audit={r['Fichier']:int(r['Nombre_lignes']) for r in rows(locate('inventory.csv', AUDIT_DIR))}
        for source,(prefix,out,original,key) in SOURCES.items():
            status_path=locate(prefix+'_row_status.csv'); baseline=int(structural[source]['source_records']); seen=bytearray(baseline+1); tally=Counter(); retained=set(); errors=0
            # Raw records are read with csv.reader because Books contains three repaired rows.
            with raw[source].open(encoding='utf-8-sig',newline='') as f:
                reader=csv.reader(f,delimiter=SEPARATORS[source],strict=True); header=next(reader); originals=[]
                for r in reader:
                    item=dict(zip(header,r)); originals.append((item.get('ISBN',''),item.get('User-ID',''),item.get('Book-Rating','')))
                    if source=='Books.csv': raw_books.add(item['ISBN'])
                    if source=='Users.csv': raw_users.add(item['User-ID'])
                    if source=='Ratings.csv': raw_rated.add(item['ISBN']); raw_active.add(item['User-ID'])
            mapping = None
            if prefix in ('ratings','themes'):
                mapping = iter(rows(locate(prefix+'_isbn_mapping.csv'))) if prefix=='ratings' else {int(m['record']):m for m in rows(locate('themes_isbn_mapping.csv'))}
            for r in rows(status_path):
                i=int(r['record']); status=r['status']; tally[status]+=1
                if not 1<=i<=baseline or i>len(originals) or seen[i]: errors+=1; continue
                seen[i]=1; isbn,user,rating=originals[i-1]
                if original and r[original] != (user if prefix=='users' else isbn): errors+=1
                if prefix=='ratings' and (r['User-ID-Raw']!=user or r['Book-Rating-Raw']!=rating): errors+=1
                if mapping is not None:
                    m = mapping.pop(i,None) if prefix=='themes' else next(mapping, None)
                    if m is None: trace_errors['missing_mapping'] += 1
                    else:
                        if prefix=='ratings':
                            orig,norm,canonical,method = (m[k] for k in ('ISBN-Raw','ISBN-Normalized','ISBN-Canonical','match_method'))
                            target = r['ISBN-Canonical']
                        else:
                            orig,norm,canonical,method = (m[k] for k in ('isbn_raw','isbn_normalized','isbn','method'))
                            target = r['isbn'] if status!='isolated' else ''
                        expected_norm = re.sub(r'[\s\-‐‑]', '', isbn)
                        if expected_norm.endswith('x'): expected_norm=expected_norm[:-1]+'X'
                        book_keys=keys['books_clean.csv']
                        expected = norm if norm in book_keys else norm.zfill(10) if re.fullmatch(r'[0-9]{7,9}',norm) and norm.zfill(10) in book_keys else ''
                        expected_method = 'direct' if expected==norm and expected else 'zero_recovery' if expected else 'unresolved'
                        if int(m['record'])!=i or orig!=isbn or norm!=expected_norm: trace_errors['original_mapping']+=1
                        if canonical!=expected or method!=expected_method or target!=canonical: trace_errors['canonical_mapping']+=1
                        if not canonical:
                            unresolved[prefix]+=1
                            if status!='isolated' or not r['reason']: trace_errors['unresolved_not_isolated']+=1
                    if prefix=='ratings':
                        pair=(r['User-ID'],r['ISBN-Canonical'])
                        if r['reason'] in ('conflicting_explicit_ratings','identical_rating','explicit_priority'):
                            rating_conflict_expected[i]=(r['status'],r['reason'],*pair)
                        if pair in conflict_pairs:
                            conflict_actual[i]=r
                        if r['User-ID'] not in keys['users_clean.csv'] and status!='isolated':
                            trace_errors['unknown_user_not_isolated']+=1
                if status=='retained':
                    k=(r['User-ID'],r['ISBN-Canonical'],r['Book-Rating'],r['Rating-Type']) if prefix=='ratings' else (r['isbn'] if prefix=='themes' else r.get(key,r.get(original)))
                    if k in retained: errors+=1
                    retained.add(k)
                elif status not in ('consolidated','isolated'): errors+=1
            if mapping is not None and (bool(mapping) if prefix=='themes' else next(mapping,None) is not None): trace_errors['extra_mapping']+=1
            ok=errors==0 and sum(seen)==baseline==len(originals)==audit[source] and retained==keys[out] and tally['retained']==counts[out]
            all_ok &= ok
            conservation.append((source,baseline,tally['retained'],tally['consolidated'],tally['isolated'],baseline-sum(seen),errors,'PASS' if ok else 'FAIL'))
        check('CQ12',all_ok,'Individual source record coverage, original identifiers and retained output keys')
        write('row_conservation.csv',['source','input','retained','consolidated','isolated','unexplained','errors','status'],conservation)
        write('before_after.csv',['source','audit_rows','final_rows'],[(n,audit[n],counts[v[1]]) for n,v in SOURCES.items()])
        write('missing_values.csv',['file','field','missing','rows','percent'],missing)
        for u in active_users: active_geo[user_country.get(u,'(unknown)')]+=1
        write('geographic_representativeness.csv',['country','registered','active','registered_percent','active_percent'],[(c,registered[c],active_geo[c],round(100*registered[c]/len(user_country),6),round(100*active_geo[c]/len(active_users),6)) for c in sorted(registered|active_geo)])
        for group,counter in [('isbn',isbn_counts),('language',languages),('description_quality',quality),('rating_type',kinds)]:
            for k,v in sorted(counter.items()): metric(group,k,v)
        metric('activity','raw_books_without_exact_rating_isbn',len(raw_books-raw_rated)); metric('activity','raw_users_without_rating',len(raw_users-raw_active)); metric('activity','final_inactive_books',counts['books_clean.csv']-len(active_books)); metric('activity','final_inactive_users',counts['users_clean.csv']-len(active_users))
        check('IR08',not any(trace_errors[k] for k in ('canonical_mapping','unresolved_not_isolated','unknown_user_not_isolated','missing_mapping','extra_mapping')),f'Unresolved isolated: {dict(unresolved)}')
        # Independently recompute the redundant-field discrepancies from normalized Themes.
        def numeric(value):
            try:
                n=Decimal(value); return n if n.is_finite() else None
            except InvalidOperation: return None
        bfields=('Book-Title','Book-Author','Publisher','Year-Of-Publication')
        book_refs={r['ISBN']:tuple(r[k] for k in bfields) for r in rows(final['books_clean.csv'], ',')}
        user_refs={int(r['User-ID']):(r['Location-Clean'],r['Age']) for r in rows(final['users_clean.csv'], ',')}
        # Only keep notes for pairs actually present in Themes.
        theme_path=INTERMEDIATE_DIR/'BookCrossingThemes_normalized.csv'
        def theme_pairs():
            for r,m in zip_longest(rows(theme_path,';'),rows(locate('themes_isbn_mapping.csv'))):
                if r is None or m is None: raise ValueError('Themes mapping length mismatch')
                if m['isbn']: yield r,m
        # Verify original Themes identifiers and note survive normalization.
        for original, normalized in zip_longest(rows(raw['BookCrossingThemes.csv'],';'),rows(theme_path,';')):
            if original is None or normalized is None or any(original[k]!=normalized[k] for k in ('User-ID','Book-Rating','ISBN')):
                trace_errors['themes_original_fields']+=1
        check('IR09',all_ok and not any(trace_errors.values()),f'Original identifiers and mapping coverage: {dict(trace_errors)}')
        wanted={(int(r['User-ID']),m['isbn']) for r,m in theme_pairs()}
        notes={(int(r['User-ID']),r['ISBN']):r['Book-Rating'] for r in rows(final['ratings_clean.csv'],',') if (int(r['User-ID']),r['ISBN']) in wanted}
        actual=Counter()
        for r,m in theme_pairs():
            key=m['isbn']; uid=int(r['User-ID']); u=user_refs.get(uid)
            comparisons=list(zip(bfields,(r[k] for k in bfields),book_refs[key]))
            comparisons += [('User-ID',r['User-ID'],r['User-ID'] if u else ''),('Location',r['Location'],u[0] if u else ''),('Age',r['Age'],u[1] if u else ''),('Book-Rating',r['Book-Rating'],notes.get((uid,key),''))]
            for field,source,reference in comparisons:
                equal=numeric(source)==numeric(reference) if field in ('Age','Year-Of-Publication','Book-Rating') else source==reference
                if not equal: actual[(m['record'],key,field,source,reference)]+=1
        documented=Counter(tuple(r[k] for k in ('record','isbn','field','source','reference')) for r in rows(locate('themes_divergences.csv')))
        check('IR10',actual==documented,f'Recomputed differences: {sum(actual.values())}; documented: {sum(documented.values())}; unmatched: {sum((actual-documented).values())+sum((documented-actual).values())}')
        for field in sorted({k[2] for k in actual}): metric('redundant_fields',field,sum(v for k,v in actual.items() if k[2]==field))
        # Reconcile null-year corrections with individual final statuses and final output.
        corrections={int(r['record']):r for r in rows(locate('books_year_corrections.csv')) if not r['clean_year']}
        expected_corrections={i:r['ISBN'] for i,r in enumerate(rows(INTERMEDIATE_DIR/'Books_normalized.csv',','),1) if not re.fullmatch(r'[0-9]+',r['Year-Of-Publication']) or not 1<=int(r['Year-Of-Publication'])<=2026}
        correction_match=expected_corrections=={i:r['ISBN'] for i,r in corrections.items()}
        null_retained=set(); null_trace=[]
        for r in rows(locate('books_row_status.csv')):
            if int(r['record']) in corrections:
                year_states[r['status']]+=1
                if r['status']=='retained': null_retained.add(r['ISBN'])
                null_trace.append((r['record'],r['ISBN'],corrections[int(r['record'])]['normalized_year'],r['status'],r['canonical_record']))
        final_null_keys={r['ISBN'] for r in rows(final['books_clean.csv'],',') if not r['Year-Of-Publication']}
        final_null=len(final_null_keys)
        check('YEAR_RECONCILIATION',correction_match and sum(year_states.values())==len(corrections) and year_states['retained']==final_null and null_retained==final_null_keys,f'Null-year source rows: {len(corrections)}; consolidated: {year_states["consolidated"]}; isolated: {year_states["isolated"]}; final: {final_null}')
        write('year_reconciliation.csv',['record','ISBN','normalized_year','status','canonical_record'],null_trace)
        for k,v in year_states.items(): metric('year_reconciliation',k,v)
        norm=list(rows(locate('normalization_summary.csv')))
        norm_ok={r['file'] for r in norm}==set(raw) and len(norm)==len(raw)
        for r in norm:
            path=INTERMEDIATE_DIR/(Path(r['file']).stem+'_structural.csv')
            current=input_hashes.setdefault(path,digest(path))
            norm_ok &= current==r['sha256_before']==r['sha256_after']
        check('NORMALIZATION_HASHES',norm_ok,'Normalization input hashes against structural files')
        for r in norm:
            for k in ('text_changed_fields','ftfy_accepted_fields','ftfy_refused_fields','residual_suspect_fields'): metric('normalization',r['file']+' '+k,r[k])
        unresolved_rows=[r for r in conflict_rows if r['status']=='isolated' and r['reason']=='conflicting_explicit_ratings']
        unresolved_pairs={(r['User-ID'],r['ISBN-Canonical']) for r in unresolved_rows}
        resolved_rows=[r for r in conflict_rows if r['status'] in ('retained','consolidated')]
        observed={int(r['record']):(r['status'],r['reason'],r['User-ID'],r['ISBN-Canonical']) for r in conflict_rows if r['status']!='retained'}
        full_conflicts={int(r['record']):r for r in conflict_rows}
        check('CONFLICT_TRACE',observed==rating_conflict_expected and len(full_conflicts)==len(conflict_rows) and full_conflicts==conflict_actual,'Rating conflict entries match row statuses and include the retained representatives')
        for k,v in [('unresolved_rating_rows',len(unresolved_rows)),('unresolved_rating_pairs',len(unresolved_pairs)),('resolved_rating_rows',len(resolved_rows))]: metric('conflicts',k,v)
        variants=list(rows(locate('themes_conflicts.csv')))
        variant_groups={}
        for r in variants: variant_groups.setdefault(r['isbn'],[]).append(r)
        enrichment_refs={r['ISBN']:(r['source_record'],r['description_clean']) for r in rows(final['book_enrichment.csv'],',')}
        unresolved_descriptions=0
        for isbn, group in variant_groups.items():
            selected=[r for r in group if r['selected'].lower()=='true']
            if len(selected)!=1 or enrichment_refs.get(isbn)!=(selected[0]['selected_record'],selected[0]['description']) or any(r['selected_record']!=selected[0]['selected_record'] for r in group):
                unresolved_descriptions+=1
        check('THEME_CONFLICT_TRACE',unresolved_descriptions==0,f'Description conflict groups without consistent selection: {unresolved_descriptions}')
        alternatives=sum(r['selected'].lower()=='false' for r in variants)
        metric('conflicts','unresolved_description_groups',unresolved_descriptions)
        metric('conflicts','resolved_description_groups',len(variant_groups)-unresolved_descriptions)
        for code,detail in [('CQ15','See missing_values.csv'),('CQ16',str(dict(isbn_counts))),('CQ17',f'Before 1900: {early}; after 2004: {late}'),('CQ18','See normalization metrics'),('CQ19',f'Unknown country: {registered["(unknown)"]}'),('CQ20','See geographic_representativeness.csv'),('CQ21',f'Uncertain: {uncertain}; see language metrics'),('CQ22',f'Short descriptions: {short}'),('CQ23',f'Enriched: {counts["book_enrichment.csv"]}/{counts["books_clean.csv"]}; quality: {dict(quality)}'),('CQ24',str(dict(kinds))),('CQ25','See row_conservation.csv'),('CQ26',f'Unresolved rating pairs: {len(unresolved_pairs)} ({len(unresolved_rows)} rows); resolved rating rows: {len(resolved_rows)}; nonselected description variants: {alternatives}; unresolved description groups: {unresolved_descriptions}')]: info(code,detail)
        check('REPORT_READ_ONLY',all(digest(p)==h for p,h in report_hashes.items()),'Source report hashes unchanged during checks')
        check('READ_ONLY',all(digest(p)==h for p,h in (before|input_hashes).items()),'Raw, intermediate and processed input hashes unchanged during checks')
    except Exception as exc:
        check('EXECUTION',False,f'{type(exc).__name__}: {exc}')
    # Missing controls are explicitly not evaluated, never silently passed.
    for i in range(1,27):
        code=f'CQ{i:02d}'
        if not any(r[0]==code for r in checks): checks.append((code,'blocking' if i<=14 else 'vigilance','NOT_RUN','Earlier execution failure'))
    write('quality_checks.csv',['check','severity','status','detail'],checks)
    write('quality_metrics.csv',['group','indicator','value'],metrics)
    write('quality_report_provenance.csv',['report','path','sha256'],provenance)
    lines=['Global quality checks V2',*[f'{c}: {s} - {d}' for c,_,s,d in checks],f'Reports: {report}']
    (report/'quality_summary.txt').write_text('\n'.join(lines)+'\n',encoding='utf-8'); print('\n'.join(lines))
    if any(sev=='blocking' and status!='PASS' for _,sev,status,_ in checks): raise RuntimeError('Blocking quality checks failed; see reports.')
    return report


if __name__=='__main__':
    run()
