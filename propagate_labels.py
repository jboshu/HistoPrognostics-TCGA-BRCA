"""
将 WSI 级标签传播到所有 tile（为 config 1/2/3 准备 tile 级标签）

使用方法:
    python propagate_labels.py --tiles_dir data\extracted_tiles_front_20x \
        --clinical_data clinical_data.xlsx --label_col Grade
"""
import os
import argparse
import pandas as pd


def propagate_labels(tiles_dir, clinical_df, label_col):
    """将 WSI 级标签传播到该 WSI 的所有 tile"""
    patients_processed = 0
    patients_skipped = 0

    for patient_id in os.listdir(tiles_dir):
        patient_dir = os.path.join(tiles_dir, patient_id)
        if not os.path.isdir(patient_dir):
            continue

        tile_info_path = os.path.join(patient_dir, 'tile_info.csv')
        if not os.path.exists(tile_info_path):
            patients_skipped += 1
            continue

        tile_df = pd.read_csv(tile_info_path)

        # 获取 WSI 级标签
        patient_row = clinical_df[clinical_df['patient_id'] == patient_id]
        if len(patient_row) == 0:
            patients_skipped += 1
            continue

        label_value = patient_row[label_col].iloc[0]

        # 将标签传播到所有 tile
        # 对于 Grade，尝试转换为数字
        if label_col == 'Grade':
            grade_map = {
                '1': 0, '2': 1, '3': 2,
                'Grade 1': 0, 'Grade 2': 1, 'Grade 3': 2,
                'Low Grade': 0, 'High Grade': 1,
            }
            if str(label_value) in grade_map:
                tile_df['Grade'] = grade_map[str(label_value)]
            else:
                # 如果无法映射，使用原始值（或 -1 表示未知）
                tile_df['Grade'] = -1
        else:
            tile_df[label_col] = label_value

        # 添加 TILs 列（占位符，使用 -1 表示无标注）
        if 'TILs' not in tile_df.columns:
            tile_df['TILs'] = -1

        tile_df.to_csv(tile_info_path, index=False)
        patients_processed += 1
        print(f"  {patient_id}: Grade={label_value} → {len(tile_df)} tiles")

    print(f"\n[INFO] 标签传播完成: {patients_processed} 例患者, {patients_skipped} 例跳过")


def main():
    parser = argparse.ArgumentParser(description='WSI级标签传播到tile级')
    parser.add_argument('--tiles_dir', required=True, help='瓦片目录')
    parser.add_argument('--clinical_data', required=True, help='临床数据文件')
    parser.add_argument('--label_col', default='Grade', help='要传播的标签列名')
    args = parser.parse_args()

    clinical_df = pd.read_excel(args.clinical_data)
    propagate_labels(args.tiles_dir, clinical_df, args.label_col)


if __name__ == '__main__':
    main()
