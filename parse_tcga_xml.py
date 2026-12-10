"""
从 TCGA GDC 下载的 XML 临床文件中解析临床数据，生成 clinical_data.xlsx

使用方法:
    python parse_tcga_xml.py --xml_dir data\raw_slides --output clinical_data.xlsx
"""
import os
import glob
import xmltodict
import pandas as pd
import argparse


def get_text(node):
    """从 XML 节点中提取 #text 值"""
    if isinstance(node, dict):
        return node.get('#text', None)
    return None


def parse_clinical_xml(xml_path):
    """解析单个 TCGA 临床 XML 文件"""
    with open(xml_path, 'r', encoding='utf-8') as f:
        data = xmltodict.parse(f.read())

    # 找到 patient 节点 (不同癌种命名空间可能不同)
    # patient 节点通常在 root 的直接子节点中, 键名格式为 "xxx:patient"
    patient = None
    root = list(data.values())[0]  # 根元素 (如 brca:tcga_bcr)

    # 首先在根元素的直接子节点中找 "*:patient"
    for key in root:
        if key.endswith(':patient') or key == 'patient':
            patient = root[key]
            break

    # 如果没找到, 尝试在二级节点中找
    if patient is None:
        for key in root:
            val = root[key]
            if isinstance(val, dict):
                for subkey in val:
                    if subkey.endswith(':patient') or subkey == 'patient':
                        patient = val[subkey]
                        break
            if patient:
                break

    if patient is None:
        return None

    record = {}

    # --- 基本信息 ---
    record['patient_id'] = get_text(patient.get('shared:bcr_patient_barcode'))
    record['Gender'] = get_text(patient.get('shared:gender'))
    record['vital_status'] = get_text(patient.get('clin_shared:vital_status'))

    # 生存时间: 优先 days_to_death, 其次 days_to_last_followup
    days_death = get_text(patient.get('clin_shared:days_to_death'))
    days_followup = get_text(patient.get('clin_shared:days_to_last_followup'))
    if days_death and days_death != '[Not Available]':
        try:
            record['survival_time'] = abs(int(days_death))
            record['event'] = 1  # 死亡事件
        except (ValueError, TypeError):
            record['survival_time'] = None
            record['event'] = None
    elif days_followup and days_followup != '[Not Available]':
        try:
            record['survival_time'] = abs(int(days_followup))
            record['event'] = 0  # 删失 (censored)
        except (ValueError, TypeError):
            record['survival_time'] = None
            record['event'] = None
    else:
        record['survival_time'] = None
        record['event'] = None

    # --- 年龄 ---
    age = get_text(patient.get('clin_shared:age_at_initial_pathologic_diagnosis'))
    try:
        record['Age'] = int(age) if age else None
    except (ValueError, TypeError):
        record['Age'] = None

    # --- BRCA 特有字段: ER/PR/HER2 ---
    er_status = get_text(patient.get('brca_shared:breast_carcinoma_estrogen_receptor_status'))
    pr_status = get_text(patient.get('brca_shared:breast_carcinoma_progesterone_receptor_status'))
    her2_ihc = get_text(patient.get('brca_shared:lab_proc_her2_neu_immunohistochemistry_receptor_status'))
    her2_fish = get_text(patient.get('brca_shared:lab_procedure_her2_neu_in_situ_hybrid_outcome_type'))

    record['ER_status'] = er_status if er_status and er_status != '[Not Available]' else 'missing'
    record['PR_status'] = pr_status if pr_status and pr_status != '[Not Available]' else 'missing'

    # HER2: 优先用 IHC receptor status, 否则用 FISH
    if her2_ihc and her2_ihc not in ['[Not Available]', '[Not Applicable]']:
        record['HER2_status'] = her2_ihc
    elif her2_fish and her2_fish not in ['[Not Available]', '[Not Applicable]']:
        record['HER2_status'] = her2_fish
    else:
        record['HER2_status'] = 'missing'

    # --- 肿瘤分期 ---
    stage_node = patient.get('shared_stage:stage_event', {})
    if isinstance(stage_node, dict):
        record['Stage'] = get_text(stage_node.get('shared_stage:pathologic_stage'))
    else:
        record['Stage'] = None

    # --- 组织学类型 ---
    record['histological_type'] = get_text(patient.get('shared:histological_type'))

    # --- 肿瘤状态 (用于判断 recurrence) ---
    cancer_status = get_text(patient.get('clin_shared:person_neoplasm_cancer_status'))
    record['cancer_status'] = cancer_status if cancer_status and cancer_status != '[Not Available]' else 'missing'

    # 推导 recurrence 标签
    if cancer_status:
        if 'TUMOR FREE' in cancer_status.upper():
            record['recurrence'] = 'No'
        elif 'WITH TUMOR' in cancer_status.upper() or 'PROGRESSION' in cancer_status.upper():
            record['recurrence'] = 'Yes'
        else:
            record['recurrence'] = 'missing'
    elif record['event'] == 1:
        record['recurrence'] = 'Yes'  # 死亡视为有不良事件
    else:
        record['recurrence'] = 'missing'

    # --- SID ---
    record['SID'] = None  # 后续统一分配

    return record


def main():
    parser = argparse.ArgumentParser(description='从 TCGA XML 解析临床数据')
    parser.add_argument('--xml_dir', required=True, help='包含 UUID 子目录的数据目录')
    parser.add_argument('--output', default='clinical_data.xlsx', help='输出文件路径')
    args = parser.parse_args()

    # 查找所有 clinical XML 文件
    xml_files = glob.glob(os.path.join(args.xml_dir, '**', '*clinical*.xml'), recursive=True)
    print(f"[INFO] 找到 {len(xml_files)} 个临床 XML 文件")

    records = []
    for xml_path in sorted(xml_files):
        try:
            record = parse_clinical_xml(xml_path)
            if record and record.get('patient_id'):
                records.append(record)
                print(f"  解析: {record['patient_id']} | "
                      f"vital={record['vital_status']} | "
                      f"survival_time={record['survival_time']} | "
                      f"recurrence={record['recurrence']}")
            else:
                print(f"  [WARN] 无法解析: {os.path.basename(xml_path)}")
        except Exception as e:
            print(f"  [ERROR] {os.path.basename(xml_path)}: {e}")

    if not records:
        print("[ERROR] 没有成功解析任何临床数据")
        return

    df = pd.DataFrame(records)

    # 分配 SID
    df['SID'] = range(1001, 1001 + len(df))

    # 填充缺失值
    for col in df.columns:
        if df[col].dtype == object:
            df[col] = df[col].fillna('missing')

    # 保存
    df.to_excel(args.output, index=False)

    print(f"\n[INFO] 临床数据生成完成: {args.output}")
    print(f"  患者数: {len(df)}")
    print(f"  列: {list(df.columns)}")
    print(f"\n[INFO] 标签分布 (recurrence):")
    print(df['recurrence'].value_counts().to_string())
    print(f"\n[INFO] 标签分布 (vital_status):")
    print(df['vital_status'].value_counts().to_string())


if __name__ == '__main__':
    main()
