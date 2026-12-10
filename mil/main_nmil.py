import os
import gc

import pandas as pd
import numpy as np
import json
import random
import torch

from datasets_nmil import *
from model_nmil import *
from train_nmil import *

import argparse

torch.cuda.empty_cache()

np.random.seed(42)
random.seed(42)
torch.manual_seed(42)


def str2bool(v):
    """Fix argparse bool parsing: bool('False') == True in Python, so use this instead."""
    if isinstance(v, bool):
        return v
    return v.lower() in ('true', '1', 'yes', 'y')


def main(args):

    # Get WSI/patients for each of the sets
    wsi_df = pd.read_excel(args.patient_set_split)
    train_wsi = wsi_df.loc[wsi_df['Set'] == 'Train', 'WSI_OLD'].to_list()
    val_wsi = wsi_df.loc[wsi_df['Set'] == 'Val', 'WSI_OLD'].to_list()
    test_wsi = wsi_df.loc[wsi_df['Set'] == 'Test', 'WSI_OLD'].to_list()

    metrics = []
    metrics_opt_all = []  # per-fold threshold-optimized metrics (from best_metrics_optimized.json)

    for i_iteration in np.arange(0, args.iterations):
        id = str(i_iteration) + '_'

        # Resume support: skip folds already completed in a previous (possibly
        # killed) run. A fold counts as complete only if its best_metrics.json
        # exists and contains AUCtest. Reuse its saved metrics so the cross-fold
        # summary stays correct without retraining from scratch.
        fold_metrics_path = args.dir_results + args.experiment_name + '/' + id + 'best_metrics.json'
        if os.path.isfile(fold_metrics_path):
            try:
                with open(fold_metrics_path) as f_done:
                    done_metrics = json.load(f_done)
            except (IOError, json.JSONDecodeError):
                done_metrics = None
            if done_metrics is not None and 'AUCtest' in done_metrics:
                print('[SKIP] fold ' + str(i_iteration) + ' already complete, reusing saved metrics')
                metrics.append([list(done_metrics.values())[1:]])
                opt_path_done = args.dir_results + args.experiment_name + '/' + id + 'best_metrics_optimized.json'
                try:
                    with open(opt_path_done) as f_opt_done:
                        metrics_opt_all.append(json.load(f_opt_done))
                except (IOError, json.JSONDecodeError):
                    pass
                continue

        # Set data generators
        dataset_train = NMILDataset(args.dir_images, args.dir_embeddings, train_wsi,
                                    classes=args.classes,
                                    clinical_dataframe=args.clinical_dataframe,
                                    data_augmentation=args.data_augmentation,
                                    channel_first=True,
                                    only_images=args.only_images,
                                    only_clinical=args.only_clinical,
                                    clinical_parameters=args.clinical_data,
                                    l2_normalize=args.l2_normalize)
        if args.balanced_sampling:
            data_generator_train = BalancedNMILDataGenerator(
                dataset_train, batch_size=1, shuffle=True,
                max_instances=args.max_instances)
            print('[INFO] Training with BalancedNMILDataGenerator (oversampling minority class)')
        else:
            data_generator_train = NMILDataGenerator(dataset_train, batch_size=1, shuffle=True,
                                                     max_instances=args.max_instances)

        dataset_val = NMILDataset(args.dir_images, args.dir_embeddings, val_wsi,
                                  classes=args.classes,
                                  clinical_dataframe=args.clinical_dataframe,
                                  data_augmentation=args.data_augmentation,
                                  channel_first=True,
                                  only_images=args.only_images,
                                  only_clinical=args.only_clinical,
                                  clinical_parameters=args.clinical_data,
                                  l2_normalize=args.l2_normalize)
        data_generator_val = NMILDataGenerator(dataset_val, batch_size=1, shuffle=False, max_instances=1000000)

        dataset_test = NMILDataset(args.dir_images, args.dir_embeddings, test_wsi,
                                   classes=args.classes,
                                   clinical_dataframe=args.clinical_dataframe,
                                   data_augmentation=args.data_augmentation,
                                   channel_first=True,
                                   only_images=args.only_images,
                                   only_clinical=args.only_clinical,
                                   clinical_parameters=args.clinical_data,
                                   l2_normalize=args.l2_normalize)
        data_generator_test = NMILDataGenerator(dataset_test, batch_size=1, shuffle=False, max_instances=1000000)

        # Set network architecture
        network = NMILArchitecture(args.classes, aggregation=args.aggregation,
                                   only_images=args.only_images, only_clinical=args.only_clinical,
                                   clinical_classes=args.clinical_data, neurons_1=args.neurons_1,
                                   neurons_2=args.neurons_2, neurons_3=args.neurons_3,
                                   neurons_att_1=args.neurons_att_1, neurons_att_2=args.neurons_att_2,
                                   dropout_rate=args.dropout_rate, attention_heads=args.attention_heads,
                                   classifier_mode=args.classifier_mode)

        if args.class_weights_enable:
            if args.class_weight_ratio > 0:
                # Manual class weight ratio (e.g. 8.0 for 8:1 weighting of minority class)
                ratio = args.class_weight_ratio
                class_weights = torch.mul(torch.softmax(torch.tensor(
                    np.array([1.0, ratio])), dim=0), 2)
            else:
                # Auto: inverse frequency
                class_weights = torch.mul(torch.softmax(torch.tensor(
                    np.array([1, len(dataset_train.y_instances) / sum(dataset_train.y_instances)])), dim=0), 2)
        else:
            class_weights = torch.ones([2])

        # Compute tversky class weight for FocalTverskyLoss FN penalty
        # Auto: n_neg/n_pos ratio (penalizes missed positives proportionally to imbalance)
        if args.tversky_class_weight > 0:
            tversky_cw = args.tversky_class_weight
        else:
            n_pos = float(sum(dataset_train.y_instances))
            n_neg = float(len(dataset_train.y_instances) - n_pos)
            tversky_cw = n_neg / max(n_pos, 1.0)
        print(f'[INFO] Tversky class_weight (FN multiplier): {tversky_cw:.2f}')

        # Perform training
        trainer = NMILTrainer(dir_out=args.dir_results + args.experiment_name + '/', network=network,
                              lr=args.lr, id=id, early_stopping=args.early_stopping, scheduler=args.scheduler,
                              virtual_batch_size=args.virtual_batch_size,
                              criterion=args.criterion, class_weights=class_weights,
                              loss_function=args.loss_function, tfl_alpha=args.tfl_alpha,
                              tfl_gamma=args.tfl_gamma, opt_name=args.opt_name,
                              grad_clip=args.grad_clip,
                              early_stop_patience=args.early_stop_patience,
                              early_stop_min_epoch=args.early_stop_min_epoch,
                              focal_alpha=args.focal_alpha,
                              focal_gamma=args.focal_gamma,
                              tversky_class_weight=tversky_cw,
                              tile_loss_weight=args.tile_loss_weight,
                              tile_inference_weight=args.tile_inference_weight,
                              weight_decay=args.weight_decay)
        trainer.train(train_generator=data_generator_train, val_generator=data_generator_val,
                      test_generator=data_generator_test, epochs=args.epochs)

        metrics.append([list(trainer.metrics.values())[1:]])

        # Collect threshold-optimized metrics for cross-fold summary (additive)
        opt_path = args.dir_results + args.experiment_name + '/' + id + 'best_metrics_optimized.json'
        try:
            with open(opt_path) as f_opt:
                metrics_opt_all.append(json.load(f_opt))
        except (IOError, json.JSONDecodeError):
            pass

        # Explicit memory cleanup between folds (prevent OOM on large cohorts)
        dataset_train.release()
        dataset_val.release()
        dataset_test.release()
        del dataset_train, dataset_val, dataset_test
        del data_generator_train, data_generator_val, data_generator_test
        del trainer, network
        gc.collect()
        torch.cuda.empty_cache()

    # Get overall metrics
    metrics = np.squeeze(np.array(metrics))

    if args.iterations > 1:
        mu = np.mean(metrics, axis=0)
        std = np.std(metrics, axis=0)

        info = "AUCtest={:.4f}({:.4f}); BA={:.4f}({:.4f}); AUCval={:.4f}({:.4f}); acc={:.4f}({:.4f}); f1={:.4f}({:.4f}); k2={:.4f}({:.4f})".format(
            mu[0], std[0], mu[4], std[4], mu[5], std[5], mu[6], std[6], mu[7], std[7], mu[8], std[8])
    else:
        info = "AUCtest={:.4f}; BA={:.4f}; AUCval={:.4f}; acc={:.4f}; f1={:.4f}; k2={:.4f}".format(
            metrics[0], metrics[4], metrics[5], metrics[6], metrics[7], metrics[8])

    f = open(args.dir_results + args.experiment_name + '/' + 'method_metrics.txt', 'w')
    f.write(info)
    f.close()

    # Cross-fold summary of threshold-optimized (val-searched) test metrics
    if metrics_opt_all:
        def _agg(key):
            vals = [m.get(key, 0) for m in metrics_opt_all]
            return float(np.mean(vals)), float(np.std(vals))
        parts = []
        for key, label in [('AUCtest', 'AUCtest'), ('ba_test', 'BA'), ('acc_test', 'acc'),
                           ('f1_test', 'f1'), ('k2_test', 'k2'), ('optimal_threshold', 'thr')]:
            mu_k, std_k = _agg(key)
            parts.append("{}={:.4f}({:.4f})".format(label, mu_k, std_k))
        info_opt = "; ".join(parts)
        with open(args.dir_results + args.experiment_name + '/' + 'method_metrics_optimized.txt', 'w') as f_mo:
            f_mo.write(info_opt)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()

    # Directories
    parser.add_argument("--dir_images", default='../data/extracted_tiles_front_20x/', type=str)
    parser.add_argument("--dir_embeddings", default='../contrastive/data/embeddings_front_20x_unsupervised/', type=str)
    parser.add_argument("--patient_set_split", default='patient_set_split.xlsx', type=str)
    parser.add_argument("--clinical_dataframe", default='clinical_data.xlsx', type=str)
    parser.add_argument("--dir_results", default='results/', type=str)
    parser.add_argument("--experiment_name", default="nmil_unsupervised", type=str)

    # Dataset
    parser.add_argument("--classes", nargs='+', default=['No_Recurrence', 'Recurrence'])
    parser.add_argument("--clinical_data", nargs='+', default=['Age', 'Gender', 'ER_status'])
    parser.add_argument("--data_augmentation", default=False, type=str2bool)

    # Architecture
    parser.add_argument("--only_images", default=True, type=str2bool)
    parser.add_argument("--only_clinical", default=False, type=str2bool)
    parser.add_argument("--aggregation", default="attentionMIL", type=str)
    parser.add_argument("--attention_heads", default=4, type=int,
                        help="Number of attention heads for improved_attention aggregation (default=4)")
    parser.add_argument("--classifier_mode", default='deep', type=str,
                        help="Classifier complexity: 'linear' (~2K params), 'shallow' (2-layer MLP), 'deep' (3-layer MLP, default)")

    # Hyperparameters
    parser.add_argument("--iterations", default=5, type=int)
    parser.add_argument("--epochs", default=200, type=int)
    parser.add_argument("--max_instances", default=64, type=int)
    parser.add_argument("--criterion", default='auc', type=str)
    parser.add_argument("--opt_name", default="sgd", type=str)
    parser.add_argument("--lr", default=1 * 1e-2, type=float)
    parser.add_argument("--loss_function", default="tversky", type=str)
    parser.add_argument("--early_stopping", default=True, type=str2bool)
    parser.add_argument("--scheduler", default=True, type=str2bool)
    parser.add_argument("--neurons_1", default=1024, type=int)
    parser.add_argument("--neurons_2", default=4096, type=int)
    parser.add_argument("--neurons_3", default=2048, type=int)
    parser.add_argument("--neurons_att_1", default=1024, type=int)
    parser.add_argument("--neurons_att_2", default=4096, type=int)
    parser.add_argument("--dropout_rate", default=0.2, type=float)
    parser.add_argument("--tfl_alpha", default=0.9, type=float)
    parser.add_argument("--tfl_gamma", default=2, type=float)
    parser.add_argument("--class_weights_enable", default=True, type=str2bool)
    parser.add_argument("--virtual_batch_size", default=1, type=int)
    parser.add_argument("--grad_clip", default=0.0, type=float,
                        help="Gradient clipping max norm (0=disabled, e.g. 1.0 for high-dim embeddings)")
    parser.add_argument("--weight_decay", default=1e-4, type=float,
                        help="L2 regularization weight for SGD optimizer (default=1e-4)")
    parser.add_argument("--l2_normalize", default=False, type=str2bool,
                        help="L2-normalize embeddings before pooling")
    parser.add_argument("--early_stop_patience", default=30, type=int,
                        help="Early stopping: stop after N epochs without improvement (default=30)")
    parser.add_argument("--early_stop_min_epoch", default=100, type=int,
                        help="Early stopping: minimum epochs before stopping (default=100)")
    parser.add_argument("--focal_alpha", default=0.75, type=float,
                        help="Focal loss: weight of positive class (default=0.75, higher=more minority focus)")
    parser.add_argument("--focal_gamma", default=2.0, type=float,
                        help="Focal loss: focusing parameter (default=2.0)")
    parser.add_argument("--class_weight_ratio", default=0, type=float,
                        help="Manual class weight ratio (0=auto from data, >0=manual e.g. 8.0)")
    parser.add_argument("--tversky_class_weight", default=0, type=float,
                        help="FocalTverskyLoss FN penalty multiplier (0=auto n_neg/n_pos, >0=manual e.g. 5.0)")
    parser.add_argument("--tile_loss_weight", default=0.5, type=float,
                        help="Weight for tile-level loss during training (0=disabled, default=0.5)")
    parser.add_argument("--tile_inference_weight", default=0.3, type=float,
                        help="Weight for tile-level predictions at inference (0=bag-only, default=0.3)")
    parser.add_argument("--balanced_sampling", default=False, type=str2bool,
                        help="Enable balanced (oversampled) training: each epoch sees all minority + "
                             "equal number of majority patients (~50:50 per epoch). Val/test unchanged.")

    args = parser.parse_args()

    if not os.path.exists(args.dir_results + args.experiment_name):
        os.mkdir(args.dir_results + args.experiment_name)

    with open(args.dir_results + args.experiment_name + '/args.txt', 'w') as f:
        json.dump(args.__dict__, f, indent=2)

    main(args)