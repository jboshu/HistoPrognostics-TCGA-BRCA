# -*- coding: utf-8 -*-
"""L3 reader study startup: build anonymized case list (R001-R157), practice cases,
answer-sheet Excel templates. Internal KEY file never leaves our side."""
import os, re, json, glob
import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

RNG = np.random.default_rng(42)
SLIDE_ROOTS = [r'F:\data\raw_slides', r'F:\data\raw_slides_200test']
OUT = r'E:\work\HistoPrognostics-main\L3_reader_study'
os.makedirs(OUT, exist_ok=True)

# ---- 1. load split ----
sp = pd.read_excel(r'K:\TCGA-BRCA\patient_set_split_800.xlsx')
sp.columns = [c.strip() for c in sp.columns]
test_pids = sorted(sp.loc[sp['Set'] == 'Test', 'WSI_OLD'].astype(str).tolist())
train_pids = sorted(sp.loc[sp['Set'] == 'Train', 'WSI_OLD'].astype(str).tolist())
print('test pids:', len(test_pids), '| train pids:', len(train_pids))

# ---- 2. scan slides, build pid -> svs path ----
pat = re.compile(r'(TCGA-[0-9A-Z]{2}-[0-9A-Z]{4})')
pid2slides = {}
n_svs = 0
for SLIDE_ROOT in SLIDE_ROOTS:
    if not os.path.isdir(SLIDE_ROOT):
        continue
    for d in os.listdir(SLIDE_ROOT):
        dp = os.path.join(SLIDE_ROOT, d)
        if not os.path.isdir(dp):
            continue
        for f in os.listdir(dp):
            if f.lower().endswith('.svs'):
                n_svs += 1
                m = pat.search(f)
                if m:
                    pid2slides.setdefault(m.group(1), []).append(os.path.join(dp, f))
print('scanned svs files:', n_svs, '| distinct pids with slides:', len(pid2slides))

def pick_primary(pid):
    """prefer DX1 of the -01Z diagnostic block; else shortest-name diagnostic slide."""
    slides = pid2slides.get(pid, [])
    if not slides:
        return None
    cands = [s for s in slides if '-01Z-' in os.path.basename(s) and 'DX1' in os.path.basename(s)]
    if cands:
        return sorted(cands)[0]
    cands = [s for s in slides if '-01Z-' in os.path.basename(s)]
    if cands:
        return sorted(cands)[0]
    return sorted(slides)[0]

resolved, missing = [], []
for pid in test_pids:
    s = pick_primary(pid)
    (resolved if s else missing).append((pid, s))
print('test resolved:', len(resolved), '| missing:', missing)

# ---- 3. anonymize & shuffle (fixed seed) ----
order = RNG.permutation(len(resolved))
rows = []
for i, idx in enumerate(order):
    pid, s = resolved[idx]
    rows.append(dict(case_id=f'R{i+1:03d}', reading_order=i + 1, source_pid=pid,
                     svs_path=s, size_gb=round(os.path.getsize(s) / 1e9, 2)))
df_key = pd.DataFrame(rows)
df_key.to_csv(os.path.join(OUT, 'l3_case_list_KEY_internal.csv'), index=False)

pub = df_key[['case_id', 'reading_order', 'size_gb']].copy()
pub.to_csv(os.path.join(OUT, 'l3_reading_order_phase1.csv'), index=False)
print('saved case lists; total size GB:', round(df_key['size_gb'].sum(), 1))

# ---- 4. practice cases (5 train-set slides) ----
prac = []
for pid in train_pids[:200]:
    s = pick_primary(pid)
    if s:
        prac.append(dict(practice_id=f'P{len(prac)+1:02d}', source_pid=pid, svs_path=s))
    if len(prac) == 5:
        break
pd.DataFrame(prac).to_csv(os.path.join(OUT, 'l3_practice_cases_KEY.csv'), index=False)
print('practice cases:', len(prac))

# ---- 5. answer templates ----
def make_template(path, phase, with_ai):
    wb = Workbook()
    hdr_fill = PatternFill('solid', fgColor='1F4E79')
    hdr_font = Font(color='FFFFFF', bold=True, size=10)
    note_font = Font(color='808080', size=9)
    ws = wb.active
    ws.title = phase
    cols = ['case_id', 'risk_binary (1=low,2=high)', 'recurrence_probability_0_100',
            'reading_time_seconds', 'confidence_1_5', 'notes']
    if with_ai:
        cols += ['ai_score_shown', 'ai_agree (1=yes,0=no)']
    for j, c in enumerate(cols, 1):
        cell = ws.cell(row=1, column=j, value=c)
        cell.fill = hdr_fill; cell.font = hdr_font
        cell.alignment = Alignment(wrap_text=True, vertical='bottom')
        ws.column_dimensions[get_column_letter(j)].width = 22
    ws.cell(row=2, column=1, value='R001').font = note_font
    ws.cell(row=2, column=2, value='(example) 1').font = note_font
    ws.cell(row=2, column=3, value='(example) 15').font = note_font
    ws.freeze_panes = 'A2'
    info = wb.create_sheet('INSTRUCTIONS')
    lines = [
        f'Phase: {phase}',
        '1) risk_binary: 1 = low risk (unlikely to recur within 5 years), 2 = high risk.',
        '2) recurrence_probability_0_100: your intuitive probability (%) of recurrence within 5 years.',
        '3) reading_time_seconds: time spent on this case (M2 includes slide review).',
        '4) confidence_1_5: 1 = guessing, 5 = very confident.',
        '5) Do NOT look up TCGA records or outcomes. Work independently from other readers.',
    ] + (['6) ai_agree: whether you kept the AI-assisted final decision (1) or overrode it (0; give reason in notes).'] if with_ai else [])
    for i, t in enumerate(lines, 1):
        info.cell(row=i, column=1, value=t)
    info.column_dimensions['A'].width = 100
    wb.save(path)

make_template(os.path.join(OUT, 'L3_answer_template_Phase1_M1_clinical_only.xlsx'), 'M1_clinical_only', False)
make_template(os.path.join(OUT, 'L3_answer_template_Phase1_M2_slide_clinical.xlsx'), 'M2_slide_clinical', False)
make_template(os.path.join(OUT, 'L3_answer_template_Phase2_M2AI.xlsx'), 'M2AI_assisted', True)
print('answer templates written')

summary = dict(n_test=len(test_pids), n_resolved=len(resolved), missing=missing,
               total_size_gb=round(df_key['size_gb'].sum(), 1), n_practice=len(prac), seed=42)
json.dump(summary, open(os.path.join(OUT, 'l3_prep_summary.json'), 'w'), ensure_ascii=False, indent=1)
print(json.dumps(summary, ensure_ascii=False))
