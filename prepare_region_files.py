"""
为 NMIL 阶段准备区域文件
将 preprocess_wsi.py 生成的区域文件复制到嵌入目录旁的正确位置

datasets_nmil.py 从以下路径读取区域文件:
    {dir_embeddings[:-1]}_regions/{SID}/region_info.csv

例如: contrastive/data/embeddings_front_20x_imagenet_regions/{SID}/region_info.csv

使用方法:
    python prepare_region_files.py --tiles_dir data\extracted_tiles_front_20x \
        --embedding_base_dir contrastive\data
"""
import os
import shutil
import argparse


def prepare_region_files(tiles_dir, embedding_base_dir):
    """为每个嵌入目录准备区域文件"""
    # 区域源目录（preprocess_wsi.py 生成的位置）
    region_source = tiles_dir + '_regions'

    if not os.path.exists(region_source):
        print(f"[WARN] 区域文件目录不存在: {region_source}")
        print("[INFO] 请确保 preprocess_wsi.py 已成功运行并生成了区域文件")
        return

    # 列出所有患者区域目录
    patient_regions = []
    for pid in os.listdir(region_source):
        pid_dir = os.path.join(region_source, pid)
        region_csv = os.path.join(pid_dir, 'region_info.csv')
        if os.path.isdir(pid_dir) and os.path.exists(region_csv):
            patient_regions.append(pid)

    print(f"[INFO] 找到 {len(patient_regions)} 例患者的区域文件")

    # 查找所有嵌入目录
    embedding_dirs = []
    if os.path.exists(embedding_base_dir):
        for dirname in os.listdir(embedding_base_dir):
            emb_path = os.path.join(embedding_base_dir, dirname)
            if os.path.isdir(emb_path) and dirname.startswith('embeddings_'):
                embedding_dirs.append(emb_path)

    if not embedding_dirs:
        print(f"[WARN] 未找到嵌入目录（以 'embeddings_' 开头的目录）")
        print(f"[INFO] 请先运行对比学习生成嵌入，然后再次运行此脚本")
        return

    print(f"[INFO] 找到 {len(embedding_dirs)} 个嵌入目录:")
    for ed in embedding_dirs:
        print(f"  {ed}")

    # 为每个嵌入目录复制区域文件
    for emb_dir in embedding_dirs:
        region_target = emb_dir + '_regions'

        if os.path.exists(region_target):
            print(f"  [SKIP] 已存在: {region_target}")
            continue

        # 复制整个区域目录树
        try:
            shutil.copytree(region_source, region_target)
            print(f"  [COPY] {region_source} → {region_target}")

            # 验证复制结果
            copied = 0
            for pid in os.listdir(region_target):
                if os.path.exists(os.path.join(region_target, pid, 'region_info.csv')):
                    copied += 1
            print(f"         验证: {copied} 例患者的 region_info.csv 已就绪")

        except Exception as e:
            print(f"  [ERROR] 复制失败: {e}")


def main():
    parser = argparse.ArgumentParser(description='准备 NMIL 区域文件')
    parser.add_argument('--tiles_dir', required=True,
                        help='瓦片目录（如 data/extracted_tiles_front_20x）')
    parser.add_argument('--embedding_base_dir', required=True,
                        help='嵌入文件的基础目录（如 contrastive/data）')
    args = parser.parse_args()

    prepare_region_files(args.tiles_dir, args.embedding_base_dir)


if __name__ == '__main__':
    main()
