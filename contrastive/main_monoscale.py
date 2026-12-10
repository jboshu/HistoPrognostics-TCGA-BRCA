import os
import sys
import argparse
import threading
from queue import Queue

import pandas as pd
import torch
import torchvision
import kornia
from losses_con import SupConLoss
from dataset_monoscale import *

torch.cuda.empty_cache()
train_gpu = torch.cuda.is_available()
torch.cuda.manual_seed(42)

# ── Command-line arguments (optional, defaults preserved for backward compat) ──
parser = argparse.ArgumentParser(description='Contrastive learning feature extraction')
parser.add_argument('--dir_images', type=str, default='extracted_tiles_front_20x/',
                    help='Directory containing extracted tiles')
parser.add_argument('--clinical_data', type=str, default='clinical_data.xlsx',
                    help='Path to clinical data Excel file')
parser.add_argument('--patient_split', type=str, default='patient_set_split.xlsx',
                    help='Path to patient split Excel file')
parser.add_argument('--models_dir', type=str, default='models/',
                    help='Directory for saving model weights')
parser.add_argument('--data_dir', type=str, default='data/',
                    help='Directory for saving embeddings')
parser.add_argument('--configs', type=str, default='0,4,5',
                    help='Comma-separated list of configs to run (e.g. 0,4,5)')
parser.add_argument('--epochs', type=int, default=15,
                    help='Number of training epochs')
parser.add_argument('--batch_size', type=int, default=8,
                    help='Training batch size')
parser.add_argument('--max_steps_per_epoch', type=int, default=0,
                    help='Max training steps per epoch (0 = unlimited, use for validation speedup)')
_args, _ = parser.parse_known_args()

# Train variables
roi_choice = 'front'  # ROI choice
mag_choice = '20x' # Magnification choice
config_run_list = [int(c.strip()) for c in _args.configs.split(',')]
# 0: ('ImageNet backbone weights')
# 1: ('Multi-task learning: Unsupervised Contrastive Loss + Binary CrossEntropy')
# 2: ('Supervised Classification with Binary CrossEntropy')
# 3: ('Supervised Contrastive Loss')
# 4: ('Unsupervised Contrastive Loss')
# 5: ('Supervised Contrastive Loss: BCG/recurrence weak labels')

generate_embedding = True  # Generate embeddings after training
supervised = True  # Supervised modality
multi_task_learning = False  # Multi-task modality
retrain_backbone = True  # Train backbone anew or load previously trained backbone

# Hyperparameters
input_shape=(3, 224, 224)
bs = _args.batch_size
lr = 0.0001
epochs = _args.epochs
alpha_ce = 0.5

# Extraction repository where tiles are stored (supports absolute paths)
dir_images = _args.dir_images
clinical_dataframe = pd.read_excel(_args.clinical_data)

# Obtain the list of valid WSI filenames
wsi_list = os.listdir(dir_images)

wsi_df = pd.read_excel(_args.patient_split)
train_list = wsi_df.loc[wsi_df['Set'] == 'Train', 'WSI_OLD'].to_list()
val_list = wsi_df.loc[wsi_df['Set'] == 'Val', 'WSI_OLD'].to_list()
test_list = wsi_df.loc[wsi_df['Set'] == 'Test', 'WSI_OLD'].to_list()

# Not all slides are annotated
if roi_choice == "anno":
    for train_wsi in (x for x in train_list if x not in wsi_list):
        train_list.remove(train_wsi)
    for val_wsi in (x for x in val_list if x not in wsi_list):
        val_list.remove(val_wsi)
    for test_wsi in (x for x in test_list if x not in wsi_list):
        test_list.remove(test_wsi)

# Chose which configuration, type of contrastive learning
print('')
for config in config_run_list:
    print('*' * 100)
    if config == 0:
        print('ImageNet backbone weights')
        retrain_backbone = False
    elif config == 1:
        print('Multi-task learning: Unsupervised Contrastive Loss + Binary CrossEntropy')
    elif config == 2:
        print('Supervised Classification with Binary CrossEntropy')
    elif config == 3:
        print('Supervised Contrastive Loss')
    elif config == 4:
        print('Unsupervised Contrastive Loss')
    elif config == 5:
        print('Supervised Contrastive Loss: BCG weak labels')
    print('*' * 100)

    weights_directory = _args.models_dir
    os.makedirs(weights_directory, exist_ok=True)
    _data_base = _args.data_dir
    os.makedirs(_data_base, exist_ok=True)
    if config == 0:
        output_dataset_directory = os.path.join(_data_base, 'embeddings_' + roi_choice + '_' + mag_choice +'_imagenet') + os.sep
        info_filename = os.path.join(_data_base, 'report_' + roi_choice + '_' + mag_choice +'_imagenet.txt')
    elif config == 1:
        output_dataset_directory = os.path.join(_data_base, 'embeddings_' + roi_choice + '_' + mag_choice +'_multi') + os.sep
        info_filename = os.path.join(_data_base, 'report_' + roi_choice + '_' + mag_choice +'_multi.txt')
    elif config == 2:
        output_dataset_directory = os.path.join(_data_base, 'embeddings_ce') + os.sep
        info_filename = os.path.join(_data_base, 'report_ce.txt')
    elif config == 3:
        output_dataset_directory = os.path.join(_data_base, 'embeddings_supervised') + os.sep
        info_filename = os.path.join(_data_base, 'report_supervised.txt')
    elif config == 5:
        output_dataset_directory = os.path.join(_data_base, 'embeddings_' + roi_choice + '_' + mag_choice +'_bcgweak') + os.sep
        info_filename = os.path.join(_data_base, 'report_' + roi_choice + '_' + mag_choice +'_bcgweak.txt')
    else:
        output_dataset_directory = os.path.join(_data_base, 'embeddings_' + roi_choice + '_' + mag_choice +'_unsupervised') + os.sep
        info_filename = os.path.join(_data_base, 'report_' + roi_choice + '_' + mag_choice +'_unsupervised.txt')

    if retrain_backbone:
        dataset_train = Dataset(dir_images, clinical_dataframe, input_shape=input_shape, augmentation=False,
                                preallocate=False, inference=False, wsi_list=train_list, config=config)
        train_generator = Generator(dataset_train, bs, shuffle=True, augmentation=False)

    # Prepare model backbone
    model = torchvision.models.densenet121(pretrained=True)
    modules = list(model.children())[:-1]

    backbone = torch.nn.Sequential(*modules, torch.nn.AdaptiveMaxPool2d(1))

    # Prepare augmentations module (torchvision CPU transforms — Kornia geometric ops
    # trigger cuSOLVER errors via torch.inverse on this CUDA 11.2 / PyTorch 1.9 setup)
    resize_transform = torchvision.transforms.Resize(input_shape[1:])  # 224×224
    cpu_transforms = torchvision.transforms.Compose([
        torchvision.transforms.Resize(input_shape[1:]),
        torchvision.transforms.RandomHorizontalFlip(p=0.5),
        torchvision.transforms.RandomAffine(degrees=45, scale=(0.95, 1.20), translate=(0.05, 0.05)),
        torchvision.transforms.ColorJitter(brightness=0.1, contrast=0.1, saturation=0.1),
    ])

    # Prepare projection head
    projection = torch.nn.Sequential(torch.nn.Linear(1024, 128),
                                     torch.nn.ReLU(),
                                     torch.nn.Linear(128, 128))

    # Prepare crossentropy classifier
    classifier = torch.nn.Sequential(torch.nn.Linear(1024, 128),
                                     torch.nn.ReLU(),
                                     torch.nn.Linear(128, 8))

    # Set loss function
    Lsimclr = SupConLoss(temperature=0.07, contrast_mode='all', base_temperature=0.07)
    Lce = torch.nn.CrossEntropyLoss().cuda()

    # Prepare optimizer
    if config not in [1, 2]:
        trainable_parameters = list(backbone.parameters()) + list(projection.parameters())
    else:
        trainable_parameters = list(backbone.parameters()) + list(projection.parameters()) + list(classifier.parameters())
    opt = torch.optim.Adam(lr=lr, params=trainable_parameters)

    ########################################################################################################################
    # TRAIN BACKBONE
    ########################################################################################################################

    if train_gpu:
        backbone.cuda()
        projection.cuda()
        classifier.cuda()
        Lsimclr.cuda()
    torch.save(backbone, weights_directory + 'backbone_imagenet.pth')

    if retrain_backbone and (config != 0):

        _max_steps = _args.max_steps_per_epoch

        for i_epoch in range(epochs):
            L_epoch = 0.0
            i_iteration = 0

            for raw_batch in train_generator:
                # Step cap for faster validation
                if _max_steps > 0 and i_iteration >= _max_steps:
                    break

                # Prepare batch inline (no prefetch thread overhead)
                X_raw, Y_raw = raw_batch
                X_cpu = torch.tensor(X_raw) if not isinstance(X_raw, torch.Tensor) else X_raw.clone()
                if X_cpu.is_cuda:
                    X_cpu = X_cpu.cpu()
                X_orig = torch.stack([resize_transform(X_cpu[i]) for i in range(X_cpu.shape[0])])
                X_aug = torch.stack([cpu_transforms(X_cpu[i]) for i in range(X_cpu.shape[0])])

                ####################
                # --- Training epoch
                model.train()

                X = X_orig.cuda().float()
                Xa = X_aug.cuda().float()
                Y = Y_raw.float() if Y_raw.is_cuda else Y_raw.cuda().float()

                # Forward original
                F_o = torch.squeeze(backbone(X))

                if (config != 2) or (config == 1):

                    # Forward augmentation
                    F_a = torch.squeeze(backbone(Xa))

                    # Projection
                    F_o_proj = projection(F_o).unsqueeze(1)
                    F_a_proj = projection(F_a).unsqueeze(1)

                    # Normalization
                    F_o_proj = torch.nn.functional.normalize(F_o_proj, dim=-1)
                    F_a_proj = torch.nn.functional.normalize(F_a_proj, dim=-1)

                    # Loss
                    if ((config == 3) or (config == 5)) and (config != 1):
                        L_iteration = Lsimclr(torch.cat([F_o_proj, F_a_proj], 1), labels=Y, mask=None)
                    else:
                        L_iteration = Lsimclr(torch.cat([F_o_proj, F_a_proj], 1), labels=None, mask=None)

                # Multi-task learning for tissue type classification
                if (config == 1) or (config == 2):

                    if sum(i != -1 for i in Y).bool():

                        Xtt = F_o[Y != -1].cuda()
                        Ytt = Y[Y != -1].cuda()

                        # Constrain the impact of the classification based in the proportion of labeled samples
                        label_prop = len(Ytt) / len(Y)

                        y_hat = torch.squeeze(classifier(Xtt))

                        if len(Ytt) == 1:
                            y_hat = torch.unsqueeze(y_hat, 0)

                        if not multi_task_learning:
                            L_iteration = alpha_ce * label_prop * Lce(y_hat, Ytt.type(torch.LongTensor).cuda())
                        else:
                            L_iteration += alpha_ce * label_prop * Lce(y_hat, Ytt.type(torch.LongTensor).cuda())

                # Backward and weights update
                L_iteration.backward()  # Backward
                opt.step()  # Update weights
                opt.zero_grad()  # Clear gradients

                L_epoch += L_iteration.cpu().detach().numpy()

                # Display training information per iteration
                info = "[INFO] Epoch {}/{}  -- Step {}/{}: L_contrastive={:.6f}".format(
                    i_epoch + 1, epochs, i_iteration + 1, len(train_generator), L_iteration.cpu().detach().numpy())
                print(info, end='\r')

                i_iteration += 1

            # Display training information per epoch
            _avg_loss = L_epoch / max(i_iteration, 1)
            _total_steps = len(train_generator) if _max_steps <= 0 else min(_max_steps, len(train_generator))
            info = "[INFO] Epoch {}/{}  -- Step {}/{}: L_contrastive={:.6f}".format(
                i_epoch + 1, epochs, i_iteration, _total_steps, _avg_loss)
            print(info, end='\n')

            f = open(info_filename, 'w')
            f.write(info)
            f.close()

            # Save last model
            if config == 1:
                torch.save(backbone, weights_directory + 'backbone_contrastive_' + roi_choice + '_' + mag_choice +'_multi.pth')
                torch.save(projection, weights_directory + 'projection_contrastive_' + roi_choice + '_' + mag_choice +'_multi.pth')
                torch.save(classifier, weights_directory + 'classifier_contrastive_' + roi_choice + '_' + mag_choice +'_multi.pth')
            elif config == 2:
                torch.save(backbone, weights_directory + 'backbone_contrastive_' + roi_choice + '_' + mag_choice +'_ce.pth')
                torch.save(classifier, weights_directory + 'classifier_contrastive_' + roi_choice + '_' + mag_choice +'_ce.pth')
            elif config == 3:
                torch.save(backbone , weights_directory + 'backbone_contrastive_' + roi_choice + '_' + mag_choice +'_supervised.pth')
                torch.save(projection, weights_directory + 'projection_contrastive_' + roi_choice + '_' + mag_choice +'_supervised.pth')
            elif config == 5:
                torch.save(backbone, weights_directory + 'backbone_contrastive_' + roi_choice + '_' + mag_choice +'_bcgweak.pth')
                torch.save(projection, weights_directory + 'projection_contrastive_' + roi_choice + '_' + mag_choice +'_bcgweak.pth')
            else:
                torch.save(backbone, weights_directory + 'backbone_contrastive_' + roi_choice + '_' + mag_choice +'_unsupervised.pth')
                torch.save(projection, weights_directory + 'projection_contrastive_' + roi_choice + '_' + mag_choice +'_unsupervised.pth')

    ########################################################################################################################
    # INFERENCE EMBEDDING GENERATION
    ########################################################################################################################

    if generate_embedding:

        if not os.path.exists(output_dataset_directory):
            os.mkdir(output_dataset_directory)

        # Load last model (weights_only=False needed for full model objects in PyTorch >=2.6)
        _lw = dict(weights_only=False)
        if config == 0:
            backbone_inference = torch.load(weights_directory + 'backbone_imagenet.pth', **_lw)
        elif config == 1:
            backbone_inference = torch.load(
                weights_directory + 'backbone_contrastive_' + roi_choice + '_' + mag_choice +'_multi.pth', **_lw)
        elif config == 2:
            backbone_inference = torch.load(
                weights_directory + 'backbone_contrastive_' + roi_choice + '_' + mag_choice +'_ce.pth', **_lw)
        elif config == 3:
            backbone_inference = torch.load(
                weights_directory + 'backbone_contrastive_' + roi_choice + '_' + mag_choice +'_supervised.pth', **_lw)
        elif config == 5:
            backbone_inference = torch.load(
                weights_directory + 'backbone_contrastive_' + roi_choice + '_' + mag_choice +'_bcgweak.pth', **_lw)
        else:
            backbone_inference = torch.load(
                weights_directory + 'backbone_contrastive_' + roi_choice + '_' + mag_choice +'_unsupervised.pth', **_lw)

        # Keep backbone on GPU for inference (benchmark: 757 tiles/sec GPU vs 25 tiles/sec CPU)
        if train_gpu:
            backbone_inference.cuda()
        backbone_inference.eval()

        # List all files to be processed
        subfolder_list = []
        filename_list = []

        # for subfolder in os.listdir(dir_images):
        embedding_extraction_list = train_list + val_list + test_list
        for subfolder in embedding_extraction_list:
            subfolder_list.append(os.path.join(dir_images, subfolder))
            filename_list.append(subfolder)

        # Optimized inference: batch I/O + vectorized resize + CPU forward
        _infer_bs = max(bs, 32)
        backbone_inference.eval()

        for wsi_folder, filename in zip(subfolder_list, filename_list):

            print(filename, flush=True)
            if os.path.exists(output_dataset_directory + filename + '.npy'):
                continue

            # If there are no tiles, skip to the next one
            if roi_choice == 'anno' and not os.path.isdir(wsi_folder): continue
            if not os.path.isdir(wsi_folder): continue
            tile_files = sorted([f for f in os.listdir(wsi_folder)
                                 if f.lower().endswith(('.jpeg', '.jpg', '.png', '.tif', '.tiff'))])
            if len(tile_files) == 0: continue

            # Just use this to know we are working on it
            np.save(output_dataset_directory + filename + '.npy', np.zeros((1, 1)))

            # Process tiles in batches with parallel I/O + GPU forward
            wsi_embeddings_list = []
            from concurrent.futures import ThreadPoolExecutor
            _io_pool = ThreadPoolExecutor(max_workers=4)

            def _load_single_tile(path):
                """Load and decode a single tile, returns None on failure"""
                try:
                    img = Image.open(path)
                    img = np.asarray(img, dtype=np.float32)
                    img = np.transpose(img, (2, 0, 1)) / 255.0
                    return img
                except Exception:
                    return None

            for batch_start in range(0, len(tile_files), _infer_bs):
                batch_paths = [os.path.join(wsi_folder, f) for f in tile_files[batch_start:batch_start + _infer_bs]]

                # Parallel tile loading via ThreadPoolExecutor
                tiles_raw = list(_io_pool.map(_load_single_tile, batch_paths))
                tiles = [t for t in tiles_raw if t is not None]
                if len(tiles) == 0:
                    continue
                batch_np = np.stack(tiles)  # (N, 3, 512, 512)
                batch_tensor = torch.from_numpy(batch_np)  # stays on CPU

                # Vectorized resize 512→224 on CPU, then transfer to GPU
                batch_resized = torch.nn.functional.interpolate(
                    batch_tensor, size=input_shape[1:], mode='bilinear', align_corners=False)

                # Forward pass on GPU
                if train_gpu:
                    batch_gpu = batch_resized.cuda()
                else:
                    batch_gpu = batch_resized
                with torch.no_grad():
                    embeddings = backbone_inference(batch_gpu)
                embeddings = torch.squeeze(embeddings.cpu())
                if len(embeddings.shape) == 1:
                    embeddings = embeddings.unsqueeze(0)

                wsi_embeddings_list.append(embeddings.numpy())

            _io_pool.shutdown(wait=False)

            # Save embeddings
            if len(wsi_embeddings_list) == 0: continue
            result = np.vstack(wsi_embeddings_list)
            np.save(output_dataset_directory + filename + '.npy', result)
            print(f'  -> {filename}: {result.shape[0]} embeddings, dim={result.shape[1]}', flush=True)

