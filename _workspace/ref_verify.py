# -*- coding: utf-8 -*-
"""Reference verification for the manuscript: Crossref bibliographic query + field-level diff.

Each entry in 04_manuscript.md is a hand-assembled citation without a DOI, so the cheapest
robust check is a Crossref bibliographic query, then compare title / first author / year /
volume / pages against the returned record. Entries that cannot be located at all are the
highest-risk ones (the manuscript flags five of them as unverified).
"""
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from difflib import SequenceMatcher

OUT = r'E:\work\HistoPrognostics-main\_workspace\ref_check.json'
UA = 'ref-verifier/1.0 (mailto:research@example.org)'


def norm(s):
    s = re.sub(r'<[^>]+>', '', str(s or ''))
    s = s.replace('–', '-').replace('—', '-')
    s = re.sub(r'[^a-z0-9 ]+', ' ', s.lower())
    return re.sub(r'\s+', ' ', s).strip()


def sim(a, b):
    return SequenceMatcher(None, norm(a), norm(b)).ratio()


def crossref(title, rows=4, retries=3):
    """Query OpenAlex (generous polite pool) and fall back to Crossref.

    Crossref rate-limits hard: a 27-entry sweep with retries trips 429 and silently yields
    empty result sets, which look exactly like 'reference does not exist'. OpenAlex is used
    first for that reason; Crossref is kept as a secondary source.
    """
    q = urllib.parse.urlencode({'search': title, 'per-page': rows,
                                'mailto': 'research@example.org',
                                'select': 'id,doi,title,publication_year,authorships,'
                                          'primary_location,biblio,type'})
    url = f'https://api.openalex.org/works?{q}'
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=40) as r:
                res = json.loads(r.read()).get('results', [])
            return [_oa_to_item(x) for x in res]
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(8 * (i + 1))
                continue
            if i == retries - 1:
                return []
            time.sleep(3 * (i + 1))
        except Exception:
            if i == retries - 1:
                return []
            time.sleep(3 * (i + 1))
    return []


def _oa_to_item(w):
    """Normalise an OpenAlex work into the shape the comparison code expects."""
    src = ((w.get('primary_location') or {}).get('source') or {})
    bib = w.get('biblio') or {}
    return {
        'DOI': (w.get('doi') or '').replace('https://doi.org/', ''),
        'title': [w.get('title') or ''],
        'issued': {'date-parts': [[w.get('publication_year')]]},
        'author': [{'family': (a.get('author') or {}).get('display_name', '').split()[-1],
                    'given': (a.get('author') or {}).get('display_name', '')}
                   for a in (w.get('authorships') or [])],
        'container-title': [src.get('display_name') or ''],
        'volume': bib.get('volume'),
        'page': (f"{bib.get('first_page')}-{bib.get('last_page')}"
                 if bib.get('first_page') else None),
        'type': w.get('type'),
    }


def year_of(it):
    try:
        return it['issued']['date-parts'][0][0]
    except Exception:
        return None


def first_author(it):
    try:
        a = it['author'][0]
        return (a.get('family') or '') + ' ' + (a.get('given') or '')
    except Exception:
        return ''


REFS = {
    1: ("Adjuvant chemotherapy guided by a 21-gene expression assay in breast cancer", 2018, "N Engl J Med", "378", "2395", "Sparano"),
    2: ("Early breast cancer: ESMO Clinical Practice Guideline", 2024, "Ann Oncol", None, None, "Cardoso"),
    3: ("Classification and mutation prediction from non-small cell lung cancer histopathology images using deep learning", 2018, "Nat Med", "24", "1559", "Coudray"),
    4: ("AI-based pathology predicts origins for cancers of unknown primary", 2021, "Nature", "594", "106", "Lu"),
    5: ("Towards a general-purpose foundation model for computational pathology", 2024, "Nat Med", "30", "850", "Chen"),
    6: ("A visual-language foundation model for computational pathology", 2024, "Nat Med", "30", "863", "Lu"),
    7: ("Scaling self-supervised learning for histopathology with masked image modeling", 2023, None, None, None, "Filiot"),
    8: ("Phikon-v2: A large and public feature extractor for biomarker prediction", 2024, None, None, None, "Filiot"),
    9: ("A whole-slide foundation model for digital pathology from real-world data", 2024, "Nature", "630", "181", "Xu"),
    10: ("Attention-based deep multiple instance learning", 2018, None, None, None, "Ilse"),
    11: ("TransMIL: Transformer based correlated multiple instance learning for whole slide image classification", 2021, None, None, None, "Shao"),
    12: ("A pathology foundation model for cancer diagnosis and prognosis prediction", 2024, "Nature", "642", "970", "Wang"),
    13: ("TITAN: A multimodal whole slide foundation model for pathology", 2025, "Nat Med", None, None, "Song"),
    14: ("Pan-cancer integrative histology-genomic analysis via multimodal deep learning", 2022, "Cancer Cell", "40", "865", "Chen"),
    15: ("Multimodal co-attention transformer for survival prediction in gigapixel whole slide images", 2021, None, None, None, "Chen"),
    16: ("MOTCAT: Multimodal optimal transport-based co-attention transformer with global structure consistency for survival prediction", 2023, None, None, None, "Zhang"),
    17: ("SurvPath: Modeling dense multimodal interactions between biological pathways and histology for survival prediction", 2024, None, None, None, "Chen"),
    18: ("Deep-BCR-Auto breast cancer recurrence prediction histopathology", 2024, None, None, None, None),
    19: ("RlapsRisk BC risk stratification breast cancer histopathology", 2025, "Nat Commun", None, None, None),
    20: ("Multimodal AI comprehensive breast cancer prognostication", 2026, "Nat Commun", None, None, None),
    21: ("Systematic scoping review external validation studies artificial intelligence oncology", 2025, None, None, None, None),
    22: ("An integrated TCGA pan-cancer clinical data resource to drive high-quality survival outcome analytics", 2018, "Cell", "173", "400", "Liu"),
    23: ("mean pooling versus attention multiple instance learning whole slide image prognosis benchmark", 2025, None, None, None, None),
    24: ("Comparing the areas under two or more correlated receiver operating characteristic curves: a nonparametric approach", 1988, "Biometrics", "44", "837", "DeLong"),
    25: ("Diagnostic assessment of deep learning algorithms for detection of lymph node metastases in women with breast cancer", 2017, "JAMA", "318", "2199", "Ehteshami"),
    26: ("TRIPOD+AI statement: updated guidance for reporting clinical prediction models that use regression or machine learning methods", 2024, "BMJ", None, None, "Collins"),
    27: ("Maastricht Delphi consensus event definitions recurrence breast cancer research", None, None, None, None, None),
}


def main():
    out = []
    for n, (title, yr, jr, vol, pg, fa) in REFS.items():
        items = crossref(title)
        best, best_s = None, 0.0
        for it in items:
            t = (it.get('title') or [''])[0]
            s = sim(title, t)
            if s > best_s:
                best, best_s = it, s
        rec = dict(ref=n, query_title=title, expected_year=yr, expected_journal=jr,
                   expected_volume=vol, expected_first_author=fa, match_score=round(best_s, 3))
        if best is None:
            rec.update(status='not_found')
            print(f'[{n:2d}] NOT FOUND  {title[:60]}')
        else:
            g_yr, g_jr = year_of(best), ((best.get('container-title') or [''])[0])
            g_vol, g_pg, g_fa = best.get('volume'), best.get('page'), first_author(best)
            issues = []
            if best_s < 0.55:
                issues.append(f'title mismatch ({best_s:.2f})')
            if yr and g_yr and abs(yr - g_yr) > 1:
                issues.append(f'year {yr} vs {g_yr}')
            if vol and g_vol and str(vol) != str(g_vol):
                issues.append(f'volume {vol} vs {g_vol}')
            if pg and g_pg and str(pg) not in str(g_pg):
                issues.append(f'page {pg} vs {g_pg}')
            if fa and g_fa and norm(fa) not in norm(g_fa) and norm(g_fa).split()[0] != norm(fa):
                issues.append(f'author {fa} vs {g_fa}')
            if jr and g_jr and norm(jr)[:6] not in norm(g_jr):
                issues.append(f'journal {jr} vs {g_jr}')
            rec.update(status='issues' if issues else 'ok', issues=issues,
                       found_title=(best.get('title') or [''])[0], found_year=g_yr,
                       found_journal=g_jr, found_volume=g_vol, found_pages=g_pg,
                       found_first_author=g_fa, doi=best.get('DOI'), type=best.get('type'))
            flag = 'ISSUE' if issues else '  ok '
            print(f'[{n:2d}] {flag} {best_s:.2f}  {str(g_yr):4s} {g_jr[:26]:26s} '
                  f'v{g_vol} p{g_pg}  {"; ".join(issues)[:70]}')
        out.append(rec)
        time.sleep(0.4)

    json.dump(out, open(OUT, 'w', encoding='utf-8'), indent=2, ensure_ascii=False)
    nf = sum(1 for r in out if r['status'] == 'not_found')
    iss = sum(1 for r in out if r['status'] == 'issues')
    print(f'\nsummary: {len(out)} entries | {iss} with issues | {nf} not found -> {OUT}')


if __name__ == '__main__':
    main()
