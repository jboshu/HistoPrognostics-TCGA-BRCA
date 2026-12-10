"""L1 Stage 0 — 准备 holdout 外部验证数据。

步骤:
  1. 选片: 每个 holdout 患者只保留 1 张主诊断切片 (优先 -01Z-00-DX1),
     用 NTFS 硬链接到 F:\\data\\raw_slides_holdout_one (不占额外空间)。
  2. 下载 262 例 BCR 临床 XML (nationwidechildrens.org_clinical.TCGA-XX.xml)。
  3. 用项目内 parse_tcga_clinical.parse_clinical_xml 解析 -> clinical_data_holdout.xlsx
     (与内部 800 例完全相同的字段与编码, SID 从 3001 开始)。
  4. 合并 Liu 2018 PanCanAtlas 的 DFI / PFI 终点 (用于 time-to-event 分析)。
  5. 生成 patient_set_split_holdout.xlsx 与质控摘要。

可重复运行 (幂等): 已下载/已硬链接的会跳过。
"""
import os, sys, json, glob, subprocess, collections
import pandas as pd

sys.path.insert(0, r'E:\work\HistoPrognostics-main')
from parse_tcga_clinical import parse_clinical_xml  # 复用内部解析器

# ---------------------------------------------------------------- paths
CURL        = r'C:\Windows\System32\curl.exe'
WS          = r'E:\work\HistoPrognostics-main\L1_holdout'
SCRATCH     = r'C:\Users\62549\.qoderworkcn\workspace\mr4nky7g2c887v1p'
RAWHOLD     = r'F:\data\raw_slides_holdout'
SEL         = r'F:\data\raw_slides_holdout_one'
XMLDIR      = r'F:\data\holdout_clinical_xml'
SLIDE_MAN   = os.path.join(SCRATCH, 'l1_holdout_slide_manifest.csv')
XML_MAN     = os.path.join(SCRATCH, 'l1_holdout_xml_manifest.json')
LIU         = os.path.join(SCRATCH, 'liu2018_brca_endpoints.csv')
RECON       = os.path.join(SCRATCH, 'l1_recon.json')

CLIN_XLSX   = os.path.join(WS, 'clinical_data_holdout.xlsx')
SPLIT_XLSX  = os.path.join(WS, 'patient_set_split_holdout.xlsx')
PROG        = os.path.join(WS, 'l1_progress.json')


def set_prog(**kw):
    p = {}
    if os.path.exists(PROG):
        try:
            p = json.load(open(PROG, encoding='utf-8'))
        except Exception:
            p = {}
    p.update(kw)
    json.dump(p, open(PROG, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def log(msg):
    print(msg, flush=True)


# ---------------------------------------------------------------- 1 选片
def select_slides():
    log('\n==== [1/5] 选片: 每患者保留 1 张主诊断切片 ====')
    m = pd.read_csv(SLIDE_MAN)
    log(f'清单: {len(m)} 张切片, {m["pid"].nunique()} 患者')
    os.makedirs(SEL, exist_ok=True)

    selected = []
    for pid, grp in m.groupby('pid'):
        cand = grp[grp['file_name'].str.contains('-01Z-00-DX1')]
        if len(cand) == 0:
            cand = grp
        row = cand.sort_values('file_name').iloc[0]
        selected.append(row)
    sel = pd.DataFrame(selected).reset_index(drop=True)

    n_ok = n_skip = 0
    for _, r in sel.iterrows():
        src = os.path.join(RAWHOLD, r['file_id'], r['file_name'])
        dst = os.path.join(SEL, r['file_name'])
        if os.path.exists(dst) and os.path.getsize(dst) > 0:
            n_skip += 1
            continue
        if not os.path.exists(src):
            log(f'  [WARN] 源缺失: {src}')
            continue
        try:
            os.link(src, dst)
            n_ok += 1
        except Exception as e:
            log(f'  [ERROR] 硬链接失败 {r["file_name"]}: {e}')
    log(f'选片完成: 新增 {n_ok}, 已存在 {n_skip}, 共 {len(sel)} 张')
    sel.to_csv(os.path.join(WS, 'selected_slides.csv'), index=False)
    set_prog(n_holdout_patients=int(sel['pid'].nunique()),
             n_selected_slides=int(len(sel)))
    return sel


# ---------------------------------------------------------------- 2 下载临床 XML
def download_xmls():
    log('\n==== [2/5] 下载 262 例 BCR 临床 XML ====')
    xm = json.load(open(XML_MAN, encoding='utf-8'))
    # 去重: 每患者取第一个 clinical XML
    seen, todo = set(), []
    for h in xm:
        pid = h['file_name'].split('.')[2]  # nationwidechildrens.org_clinical.<PID>.xml
        if pid in seen:
            continue
        seen.add(pid)
        todo.append(h)
    os.makedirs(XMLDIR, exist_ok=True)
    log(f'需 {len(todo)} 个 XML')

    n_dl = n_skip = n_fail = 0
    for i, h in enumerate(todo, 1):
        tgt = os.path.join(XMLDIR, h['file_name'])
        if os.path.exists(tgt) and os.path.getsize(tgt) > 1000:
            n_skip += 1
            continue
        url = f'https://api.gdc.cancer.gov/data/{h["file_id"]}'
        for attempt in range(3):
            try:
                subprocess.run([CURL, '-s', '--fail', '--retry', '2',
                                '-o', tgt, url], check=True, timeout=120)
                if os.path.exists(tgt) and os.path.getsize(tgt) > 1000:
                    n_dl += 1
                    break
            except Exception:
                pass
        else:
            n_fail += 1
            log(f'  [FAIL] {h["file_name"]}')
        if i % 25 == 0 or i == len(todo):
            log(f'  下载进度 {i}/{len(todo)} (新 {n_dl}, 跳过 {n_skip}, 失败 {n_fail})')
            set_prog(xml_downloaded=i, xml_total=len(todo))
    log(f'XML 下载: 新增 {n_dl}, 跳过 {n_skip}, 失败 {n_fail}')
    set_prog(xml_downloaded=len(todo), xml_total=len(todo))


# ---------------------------------------------------------------- 3 解析临床
def parse_clinical():
    log('\n==== [3/5] 解析临床 XML ====')
    records = []
    xmls = sorted(glob.glob(os.path.join(XMLDIR, '*.xml')))
    for xml in xmls:
        try:
            rec = parse_clinical_xml(xml)
            if rec['patient_id'] != 'missing':
                records.append(rec)
        except Exception as e:
            log(f'  [WARN] 解析失败 {os.path.basename(xml)}: {e}')
    df = pd.DataFrame(records).drop_duplicates('patient_id', keep='last')
    df['SID'] = range(3001, 3001 + len(df))
    priority = ['patient_id', 'SID', 'Age', 'Gender', 'ER_status', 'PR_status',
                'HER2_status', 'Stage', 'Grade', 'recurrence', 'vital_status',
                'days_to_last_followup', 'days_to_death', 'recurrence_days']
    other = [c for c in df.columns if c not in priority]
    df = df[priority + other]
    log(f'解析成功 {len(df)} 例')
    log(f'  recurrence: {df["recurrence"].value_counts().to_dict()}')
    return df


# ---------------------------------------------------------------- 4 合并 Liu 终点
def merge_liu(df):
    log('\n==== [4/5] 合并 Liu 2018 DFI/PFI 终点 ====')
    liu = pd.read_csv(LIU, low_memory=False)
    liu['pid'] = liu['bcr_patient_barcode'].astype(str).str[:12]
    liu = liu.drop_duplicates('pid').set_index('pid')
    for col in ['DFI', 'DFI.time', 'PFI', 'PFI.time']:
        def get(p):
            if p not in liu.index:
                return float('nan')
            return pd.to_numeric(liu.loc[p, col], errors='coerce')
        df[col] = df['patient_id'].map(get)
    ud = df[df['DFI'].notna() & df['DFI.time'].notna() & (df['DFI.time'] > 0)]
    up = df[df['PFI'].notna() & df['PFI.time'].notna() & (df['PFI.time'] > 0)]
    log(f'可用 DFI: {len(ud)} 例 (事件 {int((ud["DFI"]==1).sum())})')
    log(f'可用 PFI: {len(up)} 例 (事件 {int((up["PFI"]==1).sum())})')
    set_prog(usable_dfi=int(len(ud)), dfi_events=int((ud["DFI"]==1).sum()),
             usable_pfi=int(len(up)), pfi_events=int((up["PFI"]==1).sum()))
    return df


# ---------------------------------------------------------------- 5 保存
def save(df):
    log('\n==== [5/5] 保存 xlsx + split ====')
    df.to_excel(CLIN_XLSX, index=False)
    split = pd.DataFrame({'WSI_OLD': df['patient_id'], 'Set': 'Holdout'})
    split.to_excel(SPLIT_XLSX, index=False)
    log(f'clinical  -> {CLIN_XLSX} ({len(df)} 例)')
    log(f'split     -> {SPLIT_XLSX}')

    # 质控摘要
    qc = {
        'n_patients': int(len(df)),
        'recurrence': df['recurrence'].value_counts().to_dict(),
        'missing_clinical': {
            'ER': int((df['ER_status'] == 'missing').sum()),
            'PR': int((df['PR_status'] == 'missing').sum()),
            'HER2': int((df['HER2_status'] == 'missing').sum()),
            'Stage': int((df['Stage'].isna() | (df['Stage'] == 'missing')).sum()),
            'Grade': int((df['Grade'] == 'missing').sum()),
            'Age': int((pd.to_numeric(df['Age'], errors='coerce') < 0).sum()),
        },
    }
    json.dump(qc, open(os.path.join(WS, 'stage0_qc.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    log('QC: ' + json.dumps(qc, ensure_ascii=False))
    set_prog(stage0_done=True)


def main():
    set_prog(stage0_running=True, stage0_done=False)
    select_slides()
    download_xmls()
    df = parse_clinical()
    df = merge_liu(df)
    save(df)
    set_prog(stage0_running=False, stage0_done=True)
    log('\n==== Stage0 完成 ====')


if __name__ == '__main__':
    main()
