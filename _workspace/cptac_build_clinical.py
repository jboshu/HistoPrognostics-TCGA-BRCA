"""Build a CPTAC-BRCA clinical table in TCGA vocabulary so the frozen encoder is used unchanged.

Sources
-------
GDC CPTAC-2 cases      : age_at_diagnosis (days), ajcc_pathologic_stage, primary_diagnosis, gender
LinkedOmics CLI (.tsi) : ER / PR / HER2 (0=negative, 1=positive, verified against TNBC status)

Why this file exists
--------------------
`l2_inference/clinical_coding.py` is frozen: it looks values up in CLINICOPATH_DICT and
returns 0 for anything it does not recognise (see the module docstring). Feeding raw CPTAC
strings ("Infiltrating duct carcinoma, NOS") would therefore silently encode to 0 - the same
code as "Infiltrating Ductal Carcinoma" - which is fine by accident for that one value but
silently wrong for everything else. So we translate CPTAC strings into the exact TCGA
vocabulary first and let the frozen encoder do its normal job.
"""
import csv
import json
import os

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WS = os.path.join(ROOT, '_workspace')
GDC_JSON = os.path.join(WS, 'cptac_gdc_cases.json')
LO_TSI = r'K:\TCGA-BRCA\cptac_brca\HS_CPTAC_BRCA_2018_CLI.tsi'
OUT = os.path.join(WS, 'cptac_clinical_clin7.csv')

# ---- TCGA vocabulary maps ---------------------------------------------------
# Grade holds HISTOLOGY TYPE in the TCGA table, not differentiation grade.
HISTOLOGY_MAP = {
    'infiltrating duct carcinoma': 'Infiltrating Ductal Carcinoma',
    'infiltrating duct and lobular carcinoma': 'Mixed Histology (please specify)',
    'infiltrating lobular carcinoma': 'Infiltrating Lobular Carcinoma',
    'lobular carcinoma': 'Infiltrating Lobular Carcinoma',
    'infiltrating duct mixed with other types of carcinoma': 'Mixed Histology (please specify)',
    'infiltrating lobular mixed with other types of carcinoma': 'Mixed Histology (please specify)',
    'mucinous carcinoma': 'Mucinous Carcinoma',
    'metaplastic carcinoma': 'Metaplastic Carcinoma',
    'medullary carcinoma': 'Medullary Carcinoma',
    'infiltrating carcinoma': 'Infiltrating Carcinoma NOS',
}
STAGE_MAP = {
    'stage i': 'Stage I', 'stage ia': 'Stage I', 'stage ib': 'Stage I',
    'stage ii': 'Stage II', 'stage iia': 'Stage II', 'stage iib': 'Stage II',
    'stage iii': 'Stage III', 'stage iiia': 'Stage III', 'stage iiib': 'Stage III',
    'stage iiic': 'Stage III',
    'stage iv': 'Stage IV',
    'stage x': 'Stage X', 'not reported': 'missing', '': 'missing',
}


def map_histology(s):
    """Map a free-text CPTAC primary_diagnosis onto the TCGA Grade vocabulary."""
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return 'missing'
    t = str(s).lower().replace(', nos', '').strip()
    if t in HISTOLOGY_MAP:
        return HISTOLOGY_MAP[t]
    for key, val in HISTOLOGY_MAP.items():          # prefix / containment fallback
        if t.startswith(key) or key in t:
            return val
    return 'Other, specify'


def map_stage(s):
    """Stage IIB -> Stage II; unknown -> missing."""
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return 'missing'
    t = str(s).lower().strip()
    return STAGE_MAP.get(t, 'missing')


def gender_of(g):
    """GDC leaves demographic.gender null for every CPTAC-2 breast case.

    CPTAC-BRCA is a female-only invasive breast carcinoma cohort (as reported in the
    cohort's own publications and implied by the primary site), so the constant value
    'Female' is correct here rather than an imputation of unknown sex.
    """
    t = str(g or '').lower()
    if t.startswith('female'):
        return 'Female'
    if t.startswith('male'):
        return 'Male'
    return 'Female'


def main():
    # ---- GDC ----
    hits = json.load(open(GDC_JSON, encoding='utf-8'))
    gdc = {}
    for h in hits:
        if str(h.get('primary_site', '')).lower() != 'breast':
            continue
        dg = (h.get('diagnoses') or [{}])[0]
        dm = h.get('demographic') or {}
        pid = str(h['submitter_id'])
        age_days = dg.get('age_at_diagnosis')
        gdc[pid] = dict(
            patient_id=pid,
            Age=(round(float(age_days) / 365.25, 1) if age_days not in (None, '') else np.nan),
            Gender=gender_of(dm.get('gender')),
            Stage=map_stage(dg.get('ajcc_pathologic_stage')),
            Grade=map_histology(dg.get('primary_diagnosis')),
            gdc_stage_raw=dg.get('ajcc_pathologic_stage'),
            gdc_histology_raw=dg.get('primary_diagnosis'),
            gdc_tumor_grade=dg.get('tumor_grade'),
        )

    # ---- LinkedOmics ER/PR/HER2 (0=negative verified via TNBC) ----
    rr = list(csv.reader(open(LO_TSI, encoding='utf-8', errors='ignore'), delimiter='\t'))
    hdr, data = rr[0], rr[2:]
    ix = {h: i for i, h in enumerate(hdr)}

    def st(v):
        return {'0': 'Negative', '1': 'Positive'}.get(str(v).strip(), 'missing')

    lo = {}
    for r in data:
        sid = r[0]
        pid = sid[1:] if sid.startswith('X') else sid
        if not pid[:2].isdigit():
            continue                     # CPT000814-style ids have no WSI match
        lo[pid] = dict(ER_status=st(r[ix['ER']]), PR_status=st(r[ix['PR']]),
                       HER2_status=st(r[ix['HER2.Amplified']]),
                       PAM50=r[ix['PAM50']])

    # ---- merge: GDC is the spine, LinkedOmics fills receptor status ----
    rows = []
    for pid, g in gdc.items():
        o = lo.get(pid, {})
        rows.append(dict(patient_id=pid, Age=g['Age'], Gender=g['Gender'],
                         ER_status=o.get('ER_status', 'missing'),
                         PR_status=o.get('PR_status', 'missing'),
                         HER2_status=o.get('HER2_status', 'missing'),
                         Stage=g['Stage'], Grade=g['Grade'],
                         PAM50=o.get('PAM50', ''),
                         stage_raw=g['gdc_stage_raw'], histology_raw=g['gdc_histology_raw']))
    df = pd.DataFrame(rows).sort_values('patient_id').reset_index(drop=True)

    # ---- report coverage ----
    print(f'CPTAC breast cases (GDC spine): {len(df)}')
    print(f'  with receptor status from LinkedOmics: '
          f'{(df[["ER_status","PR_status","HER2_status"]] != "missing").any(axis=1).sum()}')
    print()
    for c in ['Gender', 'Stage', 'Grade', 'ER_status', 'PR_status', 'HER2_status']:
        print(f'  {c:12s} {dict(df[c].value_counts(dropna=False))}')
    print(f'  Age          n={df.Age.notna().sum()}, median {df.Age.median():.0f}, '
          f'range {df.Age.min():.0f}-{df.Age.max():.0f}')

    # ---- overlap with the slides actually downloaded ----
    dcm = r'K:\TCGA-BRCA\cptac_brca\dcm_selected'
    have = {d.split('_')[0] for d in os.listdir(dcm)} if os.path.isdir(dcm) else set()
    ov = df[df.patient_id.isin(have)]
    print(f'\nslides downloaded: {len(have)} cases | clinical overlap: {len(ov)}')
    print(f'  of those, complete CLIN7 (all 7 non-missing): '
          f'{(ov[["Age","Gender","ER_status","PR_status","HER2_status","Stage","Grade"]] != "missing").all(axis=1).sum()}')

    df.to_csv(OUT, index=False)
    print('\nwrote', OUT)


if __name__ == '__main__':
    main()
