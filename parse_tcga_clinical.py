"""
解析 TCGA 临床 XML 文件，生成框架所需的 clinical_data.xlsx

使用方法:
    python parse_tcga_clinical.py --input_dir data\raw_slides --output clinical_data.xlsx
"""
import os
import argparse
import pandas as pd
import xml.etree.ElementTree as ET


def parse_clinical_xml(xml_path):
    """从 TCGA clinical XML 中提取关键临床信息"""
    tree = ET.parse(xml_path)
    root = tree.getroot()

    def _local_name(tag):
        """从 {namespace}localname 中提取 localname"""
        if tag.startswith('{'):
            return tag.split('}', 1)[1]
        return tag

    def find_text(element, local_tag, default='missing', last=False):
        """按本地标签名在所有命名空间中查找文本。
        last=True 时返回最后一个匹配（即最新随访值）。"""
        result = default
        for elem in element.iter():
            if _local_name(elem.tag) == local_tag and elem.text and elem.text.strip():
                if not last:
                    return elem.text.strip()
                result = elem.text.strip()
        return result

    record = {}

    # ── 患者基本信息 ──
    record['patient_id'] = find_text(root, 'bcr_patient_barcode')
    record['Age'] = find_text(root, 'age_at_initial_pathologic_diagnosis')
    if record['Age'] != 'missing':
        try:
            record['Age'] = float(record['Age'])
        except:
            record['Age'] = -1
    else:
        record['Age'] = -1

    record['Gender'] = find_text(root, 'gender')

    # ── 肿瘤分期 (pathologic_stage) ──
    record['Stage'] = find_text(root, 'pathologic_stage')
    if record['Stage'] == 'missing':
        record['Stage'] = find_text(root, 'ajcc_pathologic_tumor_stage')
    # 规范化分期名称
    stage_map = {
        'Stage I': 'Stage I', 'Stage IA': 'Stage I', 'Stage IB': 'Stage I',
        'Stage II': 'Stage II', 'Stage IIA': 'Stage II', 'Stage IIB': 'Stage II',
        'Stage III': 'Stage III', 'Stage IIIA': 'Stage III', 'Stage IIIB': 'Stage III', 'Stage IIIC': 'Stage III',
        'Stage IV': 'Stage IV', 'Stage IVA': 'Stage IV', 'Stage IVB': 'Stage IV',
    }
    if record['Stage'] in stage_map:
        record['Stage'] = stage_map[record['Stage']]

    # ── 组织学分级 ──
    # TCGA-BRCA XML 通常无直接 grade 字段，依次尝试多个候选
    record['Grade'] = find_text(root, 'tumor_histological_grade')
    if record['Grade'] == 'missing':
        record['Grade'] = find_text(root, 'histological_grade')
    if record['Grade'] == 'missing':
        # 退而求其次: 用组织学类型 (Infiltrating Ductal Carcinoma 等)
        record['Grade'] = find_text(root, 'histological_type')

    # ── ER / PR / HER2 状态 ──
    # ER: breast_carcinoma_estrogen_receptor_status → "Positive"/"Negative"
    record['ER_status'] = find_text(root, 'breast_carcinoma_estrogen_receptor_status')
    if record['ER_status'] == 'missing':
        record['ER_status'] = find_text(root, 'er_status_by_ihc')

    # PR: breast_carcinoma_progesterone_receptor_status → "Positive"/"Negative"
    record['PR_status'] = find_text(root, 'breast_carcinoma_progesterone_receptor_status')
    if record['PR_status'] == 'missing':
        record['PR_status'] = find_text(root, 'pr_status_by_ihc')

    # HER2: 优先 IHC 评分 (0/1+/2+/3+), 回退到 FISH 结果, 再回退到受体状态
    her2_ihc = find_text(root, 'her2_immunohistochemistry_level_result')
    her2_fish = find_text(root, 'lab_procedure_her2_neu_in_situ_hybrid_outcome_type')
    her2_receptor = find_text(root, 'lab_proc_her2_neu_immunohistochemistry_receptor_status')

    # 综合判定 HER2:  IHC 3+ → Positive; IHC 0/1+ → Negative;
    # IHC 2+ 时看 FISH; FISH 不可用时看 receptor status
    if her2_ihc != 'missing':
        ihc_val = her2_ihc.strip()
        if ihc_val == '3+':
            record['HER2_status'] = 'Positive'
        elif ihc_val in ('0', '1+'):
            record['HER2_status'] = 'Negative'
        elif ihc_val == '2+':
            # Equivocal → 用 FISH 确认
            if her2_fish != 'missing':
                record['HER2_status'] = her2_fish  # "Positive"/"Negative"
            else:
                record['HER2_status'] = 'Equivocal'
        else:
            record['HER2_status'] = her2_ihc
    elif her2_fish != 'missing':
        record['HER2_status'] = her2_fish
    elif her2_receptor != 'missing':
        record['HER2_status'] = her2_receptor
    else:
        record['HER2_status'] = 'missing'

    # 规范化 ER / PR (HER2 已在上面处理好)
    for col in ['ER_status', 'PR_status']:
        val = str(record[col]).lower()
        if val in ('positive', 'pos'):
            record[col] = 'Positive'
        elif val in ('negative', 'neg'):
            record[col] = 'Negative'
        elif val in ('equivocal',):
            record[col] = 'Equivocal'
        else:
            record[col] = 'missing'
    # HER2 如果还未规范化 (来自 FISH/receptor 字段)，也做一次
    her2_val = str(record['HER2_status']).lower()
    if her2_val in ('positive', 'pos'):
        record['HER2_status'] = 'Positive'
    elif her2_val in ('negative', 'neg'):
        record['HER2_status'] = 'Negative'
    elif her2_val not in ('equivocal', 'missing'):
        record['HER2_status'] = record['HER2_status']  # 保持原值

    # ── 复发信息 ──
    # 1) 主标签: person_neoplasm_cancer_status (最后一次随访)
    #    "TUMOR FREE" → No, "WITH TUMOR" → Yes
    cancer_status = find_text(root, 'person_neoplasm_cancer_status', last=True)
    # 2) new_tumor_event_after_initial_treatment (YES/NO)
    new_tumor_flag = find_text(root, 'new_tumor_event_after_initial_treatment', last=True)
    # 3) 复发天数
    recurrence_days_val = find_text(root, 'days_to_new_tumor_event_after_initial_treatment')
    if recurrence_days_val == 'missing':
        recurrence_days_val = find_text(root, 'new_tumor_event_dx_days_to')

    # 判定复发
    if new_tumor_flag.upper() == 'YES':
        record['recurrence'] = 'Yes'
    elif cancer_status.upper() in ('WITH TUMOR',):
        record['recurrence'] = 'Yes'
    elif cancer_status.upper() in ('TUMOR FREE',) or new_tumor_flag.upper() == 'NO':
        record['recurrence'] = 'No'
    else:
        record['recurrence'] = 'missing'

    if recurrence_days_val != 'missing':
        try:
            record['recurrence_days'] = int(recurrence_days_val)
        except:
            record['recurrence_days'] = -1
    else:
        record['recurrence_days'] = -1

    # ── 生存信息 (取最新随访值) ──
    record['vital_status'] = find_text(root, 'vital_status', last=True)
    if record['vital_status'].lower() in ('alive', 'living'):
        record['vital_status'] = 'Alive'
    elif record['vital_status'].lower() in ('dead', 'deceased'):
        record['vital_status'] = 'Dead'
    else:
        record['vital_status'] = 'missing'

    record['days_to_last_followup'] = find_text(root, 'days_to_last_followup', last=True)
    if record['days_to_last_followup'] != 'missing':
        try:
            record['days_to_last_followup'] = int(record['days_to_last_followup'])
        except:
            record['days_to_last_followup'] = -1
    else:
        record['days_to_last_followup'] = -1

    record['days_to_death'] = find_text(root, 'days_to_death', last=True)
    if record['days_to_death'] != 'missing':
        try:
            record['days_to_death'] = int(record['days_to_death'])
        except:
            record['days_to_death'] = -1
    else:
        record['days_to_death'] = -1

    return record


def find_clinical_xmls(raw_dir):
    """在 GDC 下载目录中查找临床 XML 文件"""
    xml_files = []
    for root_dir, dirs, files in os.walk(raw_dir):
        for f in files:
            if f.endswith('.xml') and 'clinical' in f.lower():
                xml_files.append(os.path.join(root_dir, f))
    return xml_files


def main():
    parser = argparse.ArgumentParser(description='解析 TCGA 临床 XML')
    parser.add_argument('--input_dir', required=True, help='GDC 下载的原始数据目录')
    parser.add_argument('--output', default='clinical_data.xlsx', help='输出文件路径')
    args = parser.parse_args()

    print(f"[INFO] 扫描目录: {args.input_dir}")
    xml_files = find_clinical_xmls(args.input_dir)
    print(f"[INFO] 找到 {len(xml_files)} 个临床 XML 文件")

    records = []
    for xml_path in xml_files:
        try:
            record = parse_clinical_xml(xml_path)
            if record['patient_id'] != 'missing':
                records.append(record)
                print(f"  解析成功: {record['patient_id']} (Age={record['Age']}, "
                      f"recurrence={record['recurrence']}, Grade={record['Grade']})")
        except Exception as e:
            print(f"  [WARN] 解析失败 {xml_path}: {e}")

    if not records:
        print("[ERROR] 未成功解析任何临床数据！")
        return

    df = pd.DataFrame(records)

    # 去重（同一患者可能有多条记录）
    df = df.drop_duplicates(subset='patient_id', keep='last')

    # 添加整数 SID
    df['SID'] = range(1001, 1001 + len(df))

    # 调整列顺序
    priority_cols = ['patient_id', 'SID', 'Age', 'Gender', 'ER_status', 'PR_status',
                     'HER2_status', 'Stage', 'Grade', 'recurrence', 'vital_status',
                     'days_to_last_followup', 'days_to_death', 'recurrence_days']
    other_cols = [c for c in df.columns if c not in priority_cols]
    df = df[priority_cols + other_cols]

    # 保存
    df.to_excel(args.output, index=False)
    print(f"\n[INFO] 临床数据已保存至: {args.output}")
    print(f"  患者数: {len(df)}")
    print(f"  列: {list(df.columns)}")
    print(f"\n数据预览:")
    print(df[['patient_id', 'SID', 'Age', 'Gender', 'recurrence', 'Grade']].to_string())


if __name__ == '__main__':
    main()
