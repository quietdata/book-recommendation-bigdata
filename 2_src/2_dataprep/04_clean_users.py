"""DataPrep 04 V2 — conservative Users cleaning and traceability."""
import csv
import hashlib
import re
import sys
import tempfile
from collections import Counter
from datetime import datetime
from decimal import Decimal, InvalidOperation
from itertools import zip_longest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common.config import DATA_DIR, INTERMEDIATE_DIR, PROCESSED_DIR, REJECTED_DIR, DATAPREP_DIR, ENCODING, SEPARATORS

# Explicit, deliberately limited country vocabulary; unknown labels stay unknown.
COUNTRIES = set('usa|canada|united kingdom|germany|spain|australia|italy|france|portugal|new zealand|netherlands|switzerland|brazil|china|sweden|india|austria|malaysia|argentina|singapore|finland|mexico|belgium|denmark|ireland|philippines|turkey|poland|pakistan|greece|iran|chile|romania|israel|south africa|indonesia|norway|japan|croatia|nigeria|south korea|slovakia|czech republic|russia|hong kong|taiwan|costa rica|slovenia|peru|vietnam|egypt|venezuela|bulgaria|colombia|luxembourg|hungary|thailand|ghana|saudi arabia|united arab emirates|iceland|estonia|latvia|lithuania|ukraine|uruguay|ecuador|bolivia|paraguay|morocco|tunisia|algeria|kenya|bangladesh|nepal|sri lanka|malta|cyprus|jamaica|cuba|panama|guatemala|honduras|el salvador|nicaragua|dominican republic|belarus|serbia|montenegro|bosnia and herzegovina|albania|armenia|georgia|kazakhstan|uzbekistan|qatar|kuwait|oman|bahrain|jordan|lebanon|iraq|syria|afghanistan|ethiopia|tanzania|uganda|zimbabwe|zambia|senegal|cameroon|madagascar|mauritius|fiji|mongolia|cambodia|laos|myanmar|brunei|andorra|monaco|liechtenstein|san marino|bahamas|barbados|trinidad and tobago'.split('|'))
ALIASES = {'united states':'usa','united states of america':'usa','u.s.a.':'usa','us':'usa','uk':'united kingdom','u.k.':'united kingdom','españa':'spain','la france':'france','deutschland':'germany','italia':'italy','brasil':'brazil','méxico':'mexico','nederland':'netherlands'}
# Additional explicit country/territory labels observed in the V1 report.
COUNTRIES.update('belize|grenada|benin|mozambique|sudan|guyana|eritrea|azerbaijan|antigua and barbuda|moldova|yemen|botswana|papua new guinea|gabon|dominica|cape verde|rwanda|burkina faso|niger|bermuda|puerto rico|jersey|guernsey|cayman islands|côte d’ivoire'.split('|'))
ALIASES.update({"l`italia": "italy", "u.a.e": "united arab emirates", "u.a.e.": "united arab emirates", "la argentina": "argentina", "cote d`ivoire": "côte d’ivoire"})

MISSING = {'', 'n/a', 'na', 'null', 'none', 'unknown', 'not available', '?'}
FIELDS = ['User-ID','Location-Raw','Location-Clean','City','State','Country','Location-Status','Age-Raw','Age','Age-Group','Age-Status']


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
        if len(set(header)) != len(header) or (expected and header != expected):
            raise ValueError(f'Unexpected header: {path}')
        for number, row in enumerate(reader, 1):
            if len(row) != len(header):
                raise ValueError(f'Invalid structure: {path}, record {number}')
            yield dict(zip(header, row))


def user_id(value):
    value = value.strip()
    return int(value) if re.fullmatch(r'[0-9]+', value) else None


def clean_age(raw):
    if raw.strip().casefold() in MISSING:
        return '', 'Unknown', 'missing'
    try:
        age = Decimal(raw.strip())
    except InvalidOperation:
        return '', 'Unknown', 'non_numeric'
    if not age.is_finite():
        return '', 'Unknown', 'non_numeric'
    if not 5 <= age <= 100:
        return '', 'Unknown', 'out_of_range'
    if age != age.to_integral_value():
        return '', 'Unknown', 'fractional_review'
    age = int(age)
    for low, high in [(5,17),(18,24),(25,34),(35,44),(45,54),(55,64),(65,100)]:
        if low <= age <= high:
            return age, f'{low}-{high}', 'valid'


def clean_location(value):
    parts = [p.strip() for p in value.split(',')]
    if len(parts) < 3:
        return '', '', '', 'ambiguous_structure'
    # The final component is the declared country slot, even if extra
    # commas make the city/state boundary ambiguous. Never infer from city.
    key = parts[-1].casefold()
    cleaned_key = key.strip('"').strip()
    canonical = ALIASES.get(cleaned_key, cleaned_key)
    if canonical not in COUNTRIES:
        return '', '', '', 'missing_country' if cleaned_key in MISSING else 'unrecognized_country'
    if len(parts) != 3:
        return '', '', canonical, 'country_only_ambiguous_structure'
    city, state = parts[:2]
    return (city if city.casefold() not in MISSING else '',
            state if state.casefold() not in MISSING else '',
            canonical, 'alias' if canonical != key else 'recognized')


def write_csv(path, fields, records, delimiter=';', encoding='utf-8-sig'):
    with path.open('w', encoding=encoding, newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fields, delimiter=delimiter)
        writer.writeheader()
        writer.writerows(records)


def run(output_dir=None):
    report = Path(output_dir) if output_dir else DATAPREP_DIR / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    for folder in (report, PROCESSED_DIR, REJECTED_DIR):
        folder.mkdir(parents=True, exist_ok=True)
    raw = DATA_DIR / 'Users.csv'
    normalized = INTERMEDIATE_DIR / 'Users_normalized.csv'
    ratings = INTERMEDIATE_DIR / 'Ratings_normalized.csv'
    inputs = [DATA_DIR / name for name in SEPARATORS] + [normalized, ratings]
    hashes = {p: sha256(p) for p in inputs}
    active = {user_id(r['User-ID']) for r in rows(ratings, 'Ratings.csv')}
    active.discard(None)
    header = ['User-ID','Location','Age']
    counts = Counter()
    ids = set()
    countries = Counter()
    active_countries = Counter()
    age_groups = Counter()
    unresolved = Counter()
    checks = []
    with tempfile.TemporaryDirectory(dir=PROCESSED_DIR) as tmp:
        stage = Path(tmp)
        output = stage / 'users_clean.csv'
        trace = stage / 'users_row_status.csv'
        rejected = stage / 'users_rejected.csv'
        with output.open('w', encoding=ENCODING, newline='') as f, trace.open('w', encoding='utf-8-sig', newline='') as t, rejected.open('w', encoding='utf-8-sig', newline='') as j:
            writer = csv.DictWriter(f, fieldnames=FIELDS, delimiter=SEPARATORS['Users.csv'])
            writer.writeheader()
            tw = csv.writer(t, delimiter=';'); tw.writerow(['record','User-ID-Raw','status','age_status','location_status','location_changed'])
            jw = csv.writer(j, delimiter=';'); jw.writerow(['record','User-ID','Location','Age','reason'])
            for i, (original, norm) in enumerate(zip_longest(rows(raw,'Users.csv',header), rows(normalized,'Users.csv',header)), 1):
                if original is None or norm is None or any(original[k] != norm[k] for k in ('User-ID','Age')):
                    raise ValueError(f'Raw/normalized alignment failure: {i}')
                counts['input_rows'] += 1
                uid = user_id(norm['User-ID'])
                if uid is None:
                    counts['isolated'] += 1
                    jw.writerow([i,original['User-ID'],original['Location'],original['Age'],'invalid_user_id'])
                    tw.writerow([i,original['User-ID'],'isolated','','',''])
                    continue
                if uid in ids:
                    raise ValueError(f'Duplicate canonical User-ID {uid}; manual conflict review required')
                ids.add(uid)
                age, group, age_status = clean_age(original['Age'])
                city, state, country, loc_status = clean_location(norm['Location'])
                changed = original['Location'] != norm['Location']
                writer.writerow(dict(zip(FIELDS,[uid,original['Location'],norm['Location'],city,state,country,loc_status,original['Age'],age,group,age_status])))
                tw.writerow([i,original['User-ID'],'retained',age_status,loc_status,changed])
                counts['retained'] += 1
                counts['age_'+age_status] += 1
                counts['location_'+loc_status] += 1
                counts['location_text_changed'] += changed
                counts['country_identified' if country else 'country_unresolved'] += 1
                counts['location_structure_ambiguous'] += len(norm['Location'].split(',')) != 3
                counts['active_raw_ratings'] += uid in active
                countries[country or 'Unknown'] += 1
                if uid in active:
                    active_countries[country or 'Unknown'] += 1
                age_groups[group] += 1
                if not country:
                    unresolved[norm['Location'].rsplit(',',1)[-1].strip()] += 1
        # Re-read the staged output before publishing it.
        seen = set(); bad_ids = duplicates = bad_ages = 0
        for row in rows(output,'Users.csv',FIELDS):
            uid = user_id(row['User-ID'])
            bad_ids += uid is None
            duplicates += uid in seen
            seen.add(uid)
            if row['Age']:
                bad_ages += clean_age(row['Age'])[2] != 'valid'
        checks = [('CQ01', all(sha256(p)==h for p,h in hashes.items())),('CQ02',len(seen)==counts['retained']),('CQ05',bad_ids==0),('CQ06',duplicates==0),('CQ12',counts['input_rows']==counts['retained']+counts['isolated']),('CQ13',bad_ages==0),('IR02',bad_ids==duplicates==0),('GEO01',counts['country_identified']+counts['country_unresolved']==counts['retained'] and sum(countries.values())==counts['retained'] and sum(active_countries.values())==counts['active_raw_ratings'])]
        write_csv(report/'users_quality_checks.csv',['check','passed'],[dict(check=k,passed=v) for k,v in checks])
        if not all(v for _,v in checks):
            raise ValueError('Blocking quality checks failed; output not published')
        counts['age_missing_after'] = counts['retained']-counts['age_valid']
        counts['active_ids_not_in_users'] = len(active-ids)
        write_csv(report/'users_summary.csv',['metric','value'],[dict(metric=k,value=v) for k,v in sorted(counts.items())])
        write_csv(report/'users_geography.csv',['country','registered','active_raw_ratings'],[dict(country=k,registered=v,active_raw_ratings=active_countries[k]) for k,v in countries.most_common()])
        write_csv(report/'users_age_groups.csv',['age_group','count'],[dict(age_group=k,count=v) for k,v in sorted(age_groups.items())])
        write_csv(report/'users_unresolved_locations.csv',['last_component','count'],[dict(last_component=k,count=v) for k,v in unresolved.most_common()])
        write_csv(report/'users_input_hashes.csv',['file','sha256_before','sha256_after'],[dict(file=str(p),sha256_before=h,sha256_after=sha256(p)) for p,h in hashes.items()])
        trace.replace(report/trace.name)
        rejected.replace(REJECTED_DIR/rejected.name)
        output.replace(PROCESSED_DIR/output.name)
    lines = ['Users cleaning V2','Active = any interaction in normalized Ratings, provisional.','Country/territory vocabulary is conservative; historical/unknown labels remain unresolved. Country totals are exclusive; structure ambiguity is a separate overlapping indicator.','Fractional ages are isolated as missing values for review, not deleted users.'] + [f'{k}: {v}' for k,v in sorted(counts.items())] + [f'{k}: PASS' for k,v in checks]
    (report/'users_summary.txt').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print('\n'.join(lines)); print(f'Reports: {report}')
    return report


if __name__ == '__main__':
    run()
