"""
整理 GDC 下载文件 + 生成患者划分文件

功能：
1. 将分散在 UUID 子目录中的 SVS 文件统一复制/移动到 slides/ 目录，重命名为 {patient_id}.svs
2. 基于临床标签创建 Train/Val/Test 分层划分

使用方法:
    python organize_and_split.py --raw_dir data\raw_slides --slide_dir data\slides \
        --split_output patient_set_split.xlsx --clinical_data clinical_data.xlsx \
        --label_col recurrence
"""
import os
import re
import shutil
import argparse
import pandas as pd
from sklearn.model_selection import train_test_split


def extract_patient_id_from_svs(svs_filename):
    """从 SVS 文件名中提取患者条形码（如 TCGA-A8-A07G）"""
    # 格式: TCGA-A8-A07G-01Z-00-DX1.UUID.svs
    match = re.match(r'(TCGA-[A-Z0-9]{2}-[A-Z0-9]{4})', svs_filename)
    if match:
        return match.group(1)
    return None


def organize_slides(raw_dir, slide_dir):
    """将 SVS 文件从 UUID 子目录整理到统一目录"""
    os.makedirs(slide_dir, exist_ok=True)

    svs_files = []
    for root_dir, dirs, files in os.walk(raw_dir):
        for f in files:
            if f.lower().endswith('.svs'):
                svs_files.append((os.path.join(root_dir, f), f))

    print(f"[INFO] 找到 {len(svs_files)} 个 SVS 文件")

    patient_map = {}
    for full_path, filename in svs_files:
        patient_id = extract_patient_id_from_svs(filename)
        if patient_id:
            dest_path = os.path.join(slide_dir, f'{patient_id}.svs')
            if not os.path.exists(dest_path):
                shutil.copy2(full_path, dest_path)
                print(f"  复制: {filename} → {patient_id}.svs")
            else:
                print(f"  跳过: {patient_id}.svs 已存在")
            patient_map[patient_id] = dest_path
        else:
            print(f"  [WARN] 无法提取患者ID: {filename}")

    print(f"\n[INFO] 整理完成: {len(patient_map)} 例患者的 SVS 文件已保存至 {slide_dir}")
    return patient_map


def create_patient_split(clinical_df, label_col, output_path, test_ratio=0.2):
    """基于标签分层创建 Train/Val/Test 划分"""
    patient_ids = clinical_df['patient_id'].tolist()

    # 获取每个患者的标签
    labels = []
    valid_pids = []
    for pid in patient_ids:
        row = clinical_df[clinical_df['patient_id'] == pid]
        if len(row) > 0:
            val = row[label_col].iloc[0]
            if val != 'missing' and pd.notna(val):
                labels.append(str(val))
                valid_pids.append(pid)
            else:
                # 无标签的患者放入训练集
                labels.append('unknown')
                valid_pids.append(pid)

    print(f"\n[INFO] 标签分布 ({label_col}):")
    label_series = pd.Series(labels)
    print(label_series.value_counts().to_string())

    # 对于小数据集（<20例），直接按比例划分
    if len(valid_pids) < 20:
        n_test = max(1, int(len(valid_pids) * test_ratio))
        n_val = max(1, int(len(valid_pids) * 0.1))
        n_train = len(valid_pids) - n_test - n_val

        # 尽量保证测试集有正负样本
        import random
        random.seed(42)

        positive = [p for p, l in zip(valid_pids, labels) if l not in ['No', 'Alive', 'unknown']]
        negative = [p for p, l in zip(valid_pids, labels) if l in ['No', 'Alive']]
        unknown = [p for p, l in zip(valid_pids, labels) if l == 'unknown']

        random.shuffle(positive)
        random.shuffle(negative)
        random.shuffle(unknown)

        test_set = []
        val_set = []
        train_set = []

        # 测试集至少包含 1 个正样本和 1 个负样本
        if positive and negative:
            test_set.append(positive.pop(0))
            test_set.append(negative.pop(0))
        elif positive:
            test_set.extend(positive[:n_test])
            positive = positive[n_test:]
        elif negative:
            test_set.extend(negative[:n_test])
            negative = negative[n_test:]

        # 验证集
        remaining = positive + negative + unknown
        random.shuffle(remaining)

        val_set = remaining[:n_val]
        train_set = remaining[n_val:]

    else:
        # 大数据集使用分层抽样
        train_val_pids, test_pids, train_val_labels, test_labels = train_test_split(
            valid_pids, labels, test_size=test_ratio,
            stratify=labels, random_state=42)

        train_pids, val_pids = train_test_split(
            train_val_pids, test_size=0.125,
            stratify=train_val_labels, random_state=42)

        train_set = train_pids
        val_set = val_pids
        test_set = test_pids

    # 创建划分 DataFrame
    split_records = []
    for pid in train_set:
        split_records.append({'WSI_OLD': pid, 'Set': 'Train'})
    for pid in val_set:
        split_records.append({'WSI_OLD': pid, 'Set': 'Val'})
    for pid in test_set:
        split_records.append({'WSI_OLD': pid, 'Set': 'Test'})

    split_df = pd.DataFrame(split_records)
    split_df.to_excel(output_path, index=False)

    print(f"\n[INFO] 患者划分完成:")
    print(f"  训练集: {len(train_set)} 例")
    print(f"  验证集: {len(val_set)} 例")
    print(f"  测试集: {len(test_set)} 例")
    print(f"  保存至: {output_path}")

    return split_df


def main():
    parser = argparse.ArgumentParser(description='整理 GDC 下载文件 + 创建患者划分')
    parser.add_argument('--raw_dir', required=True, help='GDC 下载的原始数据目录')
    parser.add_argument('--slide_dir', default='data/slides', help='整理后的 SVS 目录')
    parser.add_argument('--split_output', default='patient_set_split.xlsx', help='划分文件输出路径')
    parser.add_argument('--clinical_data', default='clinical_data.xlsx', help='临床数据文件')
    parser.add_argument('--label_col', default='recurrence', help='用于划分的标签列名')
    args = parser.parse_args()

    # Step 1: 整理 SVS 文件
    patient_map = organize_slides(args.raw_dir, args.slide_dir)

    # Step 2: 创建患者划分
    if os.path.exists(args.clinical_data):
        clinical_df = pd.read_excel(args.clinical_data)
        # 只保留有对应 SVS 文件的患者
        clinical_df = clinical_df[clinical_df['patient_id'].isin(patient_map.keys())]
        if len(clinical_df) > 0:
            create_patient_split(clinical_df, args.label_col, args.split_output)
        else:
            print("[WARN] 临床数据中没有匹配的患者，创建随机划分")
            pids = list(patient_map.keys())
            import random
            random.shuffle(pids)
            n = len(pids)
            records = []
            for i, pid in enumerate(pids):
                if i < int(n * 0.7):
                    records.append({'WSI_OLD': pid, 'Set': 'Train'})
                elif i < int(n * 0.8):
                    records.append({'WSI_OLD': pid, 'Set': 'Val'})
                else:
                    records.append({'WSI_OLD': pid, 'Set': 'Test'})
            pd.DataFrame(records).to_excel(args.split_output, index=False)
    else:
        print(f"[WARN] 临床数据文件不存在: {args.clinical_data}，创建随机划分")
        pids = list(patient_map.keys())
        import random
        random.shuffle(pids)
        n = len(pids)
        records = []
        for i, pid in enumerate(pids):
            if i < int(n * 0.7):
                records.append({'WSI_OLD': pid, 'Set': 'Train'})
            elif i < int(n * 0.8):
                records.append({'WSI_OLD': pid, 'Set': 'Val'})
            else:
                records.append({'WSI_OLD': pid, 'Set': 'Test'})
        pd.DataFrame(records).to_excel(args.split_output, index=False)


if __name__ == '__main__':
    main()
