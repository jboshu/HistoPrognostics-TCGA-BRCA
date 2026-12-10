import os

import numpy as np
import pandas as pd
import random


# Parameters
clinicopatholigcal_dict = {
    'Gender': {
        'Male': 0,
        'Female': 1,
        'MALE': 0,
        'FEMALE': 1,
        'missing': 2},
    'Smoking': {
        'No': 0,
        'Yes': 1,
        'stopped': 2,
        'missing': 3},
    'ER_status': {
        'Positive': 0,
        'Negative': 1,
        'Equivocal': 2,
        'Indeterminate': 2,
        'missing': 3},
    'PR_status': {
        'Positive': 0,
        'Negative': 1,
        'Equivocal': 2,
        'Indeterminate': 2,
        'missing': 3},
    'HER2_status': {
        'Negative': 0,
        'Positive': 1,
        'Equivocal': 2,
        'Indeterminate': 2,
        'missing': 3},
    'Stage': {
        'Stage I': 0,
        'Stage II': 1,
        'Stage III': 2,
        'Stage IV': 3,
        'Stage X': 4,
        'missing': 5},
    'Grade': {
        'Infiltrating Ductal Carcinoma': 0,
        'Infiltrating Lobular Carcinoma': 1,
        'Mixed Histology (please specify)': 2,
        'Mucinous Carcinoma': 3,
        'Metaplastic Carcinoma': 4,
        'Medullary Carcinoma': 5,
        'Infiltrating Carcinoma NOS': 6,
        'Other, specify': 7,
        'missing': 8},
}


class NMILDataset(object):

    def __init__(self, dir_images, dir_embeddings, list_of_wsi, classes, clinical_dataframe,
                 data_augmentation, channel_first,
                 only_images, only_clinical, clinical_parameters,
                 l2_normalize=False):
        'Initialize internal state'

        self.dir_images = dir_images
        self.dir_embeddings = dir_embeddings
        self.list_of_wsi = list_of_wsi
        self.classes = classes
        self.data_augmentation = data_augmentation
        self.channel_first = channel_first
        self.only_images = only_images
        self.only_clinical = only_clinical
        self.clinical_parameters = clinical_parameters
        self.l2_normalize = l2_normalize
        self.clinical_dataframe = pd.read_excel(clinical_dataframe)

        self.D = dict()
        self.bag_id = []

        # Lazy loading: store per-patient .npy paths instead of loading all into RAM
        self._patient_npy_paths = {}   # SID -> .npy file path
        self._patient_tile_counts = {}  # SID -> number of tiles
        self._emb_cache = {}           # per-instance LRU cache (patient_list_idx -> array)
        self._emb_dim = 0

        # Organize bags in the form of dictionary: one key clusters indexes from all instances
        self.region_id = []
        i = 0

        # Extract embeddings, bag and region belongings
        for SID in self.list_of_wsi:

            npy_path = os.path.join(self.dir_embeddings, SID) + '.npy'
            if not os.path.exists(npy_path):
                continue

            # Load temporarily only for validation and shape check (mmap avoids reading full data)
            embeddings = np.load(npy_path, mmap_mode='r')

            # Validate embedding shape — skip patients with corrupted/incompatible embeddings
            if embeddings.ndim != 2 or embeddings.shape[1] < 1:
                print(f'[WARNING]: Skipping {SID}: invalid embedding shape {embeddings.shape}')
                continue

            n_tiles = embeddings.shape[0]
            self._emb_dim = embeddings.shape[1]
            del embeddings  # Free memory — will be loaded on demand via cache

            # Store path for lazy loading
            self._patient_npy_paths[SID] = npy_path

            region_info_dataframe = pd.read_csv(os.path.join(self.dir_images.rstrip('/\\') + '_regions', SID, 'region_info.csv'))
            wsi_image_folder = os.path.join(self.dir_images, SID)

            # Pre-build fast dict lookup for region matching (avoids per-tile pandas queries)
            region_dict = {}
            for _, row in region_info_dataframe.iterrows():
                region_dict[(int(row['X_coor']), int(row['Y_coor']))] = int(row['Region'])

            # Multiple regions per patient, in different WSIs
            if SID in self.D:
                region_addition = max([self.region_id[instance] for instance in self.D[SID]]) + 1
            else:
                region_addition = 0

            # Append embeddings indexes to dict — filter to image files only (match embedding generation order)
            tile_files = [f for f in os.listdir(wsi_image_folder)
                          if f.lower().endswith(('.jpeg', '.jpg', '.png', '.tif', '.tiff'))]
            tile_count_for_patient = 0
            for current_wsi_index, traceback_image_filename in zip(range(n_tiles), tile_files):

                if SID not in self.D:
                    self.D[SID] = [i]
                    self.bag_id.append(SID)
                else:
                    self.D[SID].append(i)

                x_coor, y_coor = int(traceback_image_filename.split('_')[0]), int(traceback_image_filename.split('_')[1].split('.')[0])
                region_value = region_dict.get((x_coor, y_coor), 0)
                self.region_id.append(region_value + region_addition)
                tile_count_for_patient += 1
                i += 1

            self._patient_tile_counts[SID] = tile_count_for_patient

        # Store ordered list of unique patient SIDs (for clinical-only mode indexing)
        self.patient_keys = list(self.D.keys())

        # Total number of tiles across all patients
        self._total_tiles = i

        # Generate indexes according to the number of tiles
        self.indexes = np.arange(self._total_tiles)

        # Build compact index mapping: global_tile_index -> (patient_list_idx, local_tile_idx)
        # This enables lazy per-patient loading while preserving the global-index interface
        self._patient_list = list(self.D.keys())  # ordered patient SIDs
        _patient_idx_arr = np.empty(self._total_tiles, dtype=np.int32)
        _local_idx_arr = np.empty(self._total_tiles, dtype=np.int32)
        for p_idx, SID in enumerate(self._patient_list):
            for local_idx, global_idx in enumerate(self.D[SID]):
                _patient_idx_arr[global_idx] = p_idx
                _local_idx_arr[global_idx] = local_idx
        self._tile_patient_idx = _patient_idx_arr
        self._tile_local_idx = _local_idx_arr

        print(f'[INFO]: Lazy loading mode: {self._total_tiles} tiles from '
              f'{len(self._patient_list)} patients (dim={self._emb_dim}), '
              f'embeddings loaded on demand with LRU cache (maxsize=12)')

        # Build patient-level clinical data lookup (fast, O(patients) not O(tiles))
        self._patient_clinical = {}
        for SID in self.D.keys():
            clinical_data_id = []
            for clinical_parameter in self.clinical_parameters:
                pid_row = self.clinical_dataframe.loc[self.clinical_dataframe['patient_id'] == SID]
                if len(pid_row) == 0:
                    try:
                        pid_row = self.clinical_dataframe.loc[self.clinical_dataframe['SID'] == int(SID)]
                    except Exception:
                        clinical_data_id.append(0)
                        continue
                if len(pid_row) == 0:
                    clinical_data_id.append(0)
                    continue
                clinical_feature = pid_row[clinical_parameter].item()
                if clinical_parameter in ('Yrs_age', 'Age'):
                    # Scale to ~[0,1] range (raw 26-90) so age magnitude is comparable to
                    # L2-normalized embedding dims and the 0-8 categorical codes
                    clinical_data_id.append(clinical_feature / 100.0 if not isinstance(clinical_feature, float) or not np.isnan(clinical_feature) else 0)
                else:
                    if isinstance(clinical_feature, float) and np.isnan(clinical_feature):
                        clinical_data_id.append(len(clinicopatholigcal_dict.get(clinical_parameter, {'missing': 0})) - 1)
                    elif clinical_parameter in clinicopatholigcal_dict and clinical_feature in clinicopatholigcal_dict[clinical_parameter]:
                        clinical_data_id.append(clinicopatholigcal_dict[clinical_parameter][clinical_feature])
                    else:
                        clinical_data_id.append(0)
            self._patient_clinical[SID] = clinical_data_id

        # Build tile-indexed clinical_data from D mapping (avoids storing/parsing millions of paths)
        self.clinical_data = [None] * self._total_tiles
        for SID, global_indices in self.D.items():
            clin = self._patient_clinical.get(SID, [0] * len(self.clinical_parameters))
            for gidx in global_indices:
                self.clinical_data[gidx] = clin

        # If clinical only, the number of indexes corresponds to the number of patients
        if self.only_clinical:
            self.indexes = np.arange(len(self.D.keys()))
        # else: lazy loading — embeddings loaded on demand via _load_patient_embeddings()

        # Load instance labels using patient-level lookup (fast)
        self._patient_labels = {}
        for SID in self.D.keys():
            patient_row = self.clinical_dataframe.loc[self.clinical_dataframe['patient_id'] == SID]
            if len(patient_row) == 0:
                try:
                    patient_row = self.clinical_dataframe.loc[self.clinical_dataframe['SID'] == int(SID)]
                except Exception:
                    self._patient_labels[SID] = 0
                    continue
            if len(patient_row) > 0:
                self._patient_labels[SID] = (1 if str(patient_row['recurrence'].item()) == 'Yes' else 0)
            else:
                self._patient_labels[SID] = 0

        self.y_instances = np.zeros(self._total_tiles, dtype=np.float32)
        for SID, global_indices in self.D.items():
            label = self._patient_labels.get(SID, 0)
            if label == 1:
                for gidx in global_indices:
                    self.y_instances[gidx] = 1.0


    def _load_patient_embeddings(self, patient_list_idx):
        """Load a single patient's embedding .npy file (per-instance LRU cache, max 12)."""
        if patient_list_idx in self._emb_cache:
            return self._emb_cache[patient_list_idx]
        # Evict oldest if cache full
        if len(self._emb_cache) >= 12:
            oldest_key = next(iter(self._emb_cache))
            del self._emb_cache[oldest_key]
        SID = self._patient_list[patient_list_idx]
        arr = np.load(self._patient_npy_paths[SID]).astype(np.float32)
        self._emb_cache[patient_list_idx] = arr
        return arr

    def release(self):
        """Explicitly release cached embeddings (call between folds to free RAM)."""
        self._emb_cache.clear()

    def get_all_embeddings(self):
        """Load and concatenate ALL patient embeddings into a single array (for rare bulk operations).
        WARNING: This loads everything into RAM — only use for small datasets or one-off evaluation."""
        arrays = []
        for p_idx in range(len(self._patient_list)):
            arrays.append(self._load_patient_embeddings(p_idx))
        return np.concatenate(arrays, axis=0)

    def __len__(self):
        'Denotes the total number of samples'
        return len(self.indexes)

    def __getitem__(self, index):
        'Generates one sample of data'

        # Select sample (index is tile-level from NMILDataGenerator)
        if self.only_clinical:
            x = None
            # For clinical-only mode, index is patient-level
            return x, self.clinical_data[index], 0
        else:
            # Lazy load: find which patient this tile belongs to, load from cache
            p_idx = int(self._tile_patient_idx[index])
            l_idx = int(self._tile_local_idx[index])
            patient_emb = self._load_patient_embeddings(p_idx)
            x = patient_emb[l_idx]

        return x, self.clinical_data[index], self.region_id[index]


class NMILDataGenerator(object):

    def __init__(self, dataset, batch_size, shuffle, max_instances):
        'Initialize internal state'

        self.dataset = dataset
        self.batch_size = batch_size
        self.shuffle = shuffle
        self.indexes = np.arange(len(self.dataset.bag_id))
        self.max_instances = max_instances

        self._idx = 0
        self._epoch = 1
        self._reset()

    def __len__(self):
        'Denotes the total number of samples'

        N = len(self.indexes)
        b = self.batch_size
        return N // b + bool(N % b)

    def __iter__(self):

        return self

    def __next__(self):
        'Generates one sample of data'

        # If dataset is completed, stop iterator
        if self._idx >= len(self.indexes):
            self._epoch += 1
            self._reset()
            raise StopIteration()

        # Select instances from bag
        if self.dataset.only_clinical:
            SID = self.dataset.patient_keys[self.indexes[self._idx]]
        else:
            SID = self.dataset.bag_id[self.indexes[self._idx]]
        embeddings_id = self.dataset.D[SID]

        # Get bag-level label
        Y = np.zeros((2,))
        if self.dataset.only_clinical:
            current_y = int(self.dataset._patient_labels.get(SID, 0))
            Y[current_y] = 1
        else:
            # Look up recurrence label by patient_id (string) or SID (integer)
            pid_row = self.dataset.clinical_dataframe.loc[self.dataset.clinical_dataframe['patient_id'] == SID]
            if len(pid_row) == 0:
                pid_row = self.dataset.clinical_dataframe.loc[self.dataset.clinical_dataframe['SID'] == int(SID)]
            recurrence_label = (1 if pid_row['recurrence'].item() == 'Yes' else 0)
            Y[recurrence_label] = 1

        # Memory limitation of patches in one slide
        if not self.dataset.only_clinical:
            if len(embeddings_id) > self.max_instances:
                embeddings_id = random.sample(embeddings_id, self.max_instances)
            elif len(embeddings_id) < 4:
                embeddings_id.extend(embeddings_id)

        # Load images and include into the batch
        X = []
        region_info = []
        if self.dataset.only_clinical:
            for i in embeddings_id:
                x, clinical_data_id, region_info_id = self.dataset.__getitem__(i)
            X = None
        else:
            for i in embeddings_id:
                x, clinical_data_id, region_info_id = self.dataset.__getitem__(i)
                X.append(x)
                region_info.append(region_info_id)

        # Update bag index iterator
        self._idx += self.batch_size

        # Apply embedding augmentation (training only)
        if self.dataset.data_augmentation and not self.dataset.only_clinical:
            X_arr = np.array(X).astype('float32')
            # Gaussian noise injection (std=0.01)
            X_arr = X_arr + np.random.randn(*X_arr.shape).astype('float32') * 0.01
            # Feature dropout: randomly mask 10% of embedding dimensions
            mask = np.random.binomial(1, 0.9, X_arr.shape).astype('float32')
            X_arr = X_arr * mask
            X = X_arr

        # L2-normalize embeddings (improves pooling stability for high-dim embeddings)
        if self.dataset.l2_normalize and not self.dataset.only_clinical:
            X_arr = np.array(X).astype('float32')
            norms = np.linalg.norm(X_arr, axis=-1, keepdims=True)
            norms = np.maximum(norms, 1e-8)
            X_arr = X_arr / norms
            X = X_arr

        # only_clinical mode: X is None (no image embeddings) — return as-is
        if X is None:
            X_out = None
        else:
            X_out = np.array(X).astype('float32')

        return X_out, np.array(Y).astype('float32'), \
                   np.array(clinical_data_id).astype('float32'), np.array(region_info).astype('int32')

    def _reset(self):
        'Reset sampling generation'

        if self.shuffle:
            random.shuffle(self.indexes)
        self._idx = 0


class BalancedNMILDataGenerator(object):
    """Balanced batch sampler for NMILDataGenerator that addresses class imbalance
    via oversampling the minority class.

    Each epoch yields: all minority-class patients + the same number of randomly
    sampled majority-class patients.  Epoch length = 2 * n_minority patients.
    This keeps the effective class ratio at ~50:50 per epoch while still exposing
    the model to different majority patients across epochs.

    The interface is identical to NMILDataGenerator so it can be used as a
    drop-in replacement in the training loop.
    """

    def __init__(self, dataset, batch_size, shuffle, max_instances):
        self.dataset = dataset
        self.batch_size = batch_size
        self.shuffle = shuffle
        self.max_instances = max_instances

        # Separate patient SIDs by class using patient-level labels
        self._pos_patients = []  # Recurrence (label=1, minority)
        self._neg_patients = []  # No_Recurrence (label=0, majority)
        for SID in self.dataset.bag_id:
            label = self.dataset._patient_labels.get(SID, 0)
            if label == 1:
                if SID not in self._pos_patients:
                    self._pos_patients.append(SID)
            else:
                if SID not in self._neg_patients:
                    self._neg_patients.append(SID)

        self._n_pos = len(self._pos_patients)
        self._n_neg = len(self._neg_patients)
        self._n_minority = min(self._n_pos, self._n_neg)

        print(f'[INFO] BalancedNMILDataGenerator: n_pos={self._n_pos}, '
              f'n_neg={self._n_neg}, minority={self._n_minority}, '
              f'epoch_length={2 * self._n_minority} patients')

        # Iterator state
        self._epoch_schedule = []  # list of SIDs for current epoch
        self._idx = 0
        self._epoch = 1
        self._reset()

    def __len__(self):
        """Number of batches per epoch (batch_size is always 1 for patient-level)."""
        return len(self._epoch_schedule) // self.batch_size + bool(len(self._epoch_schedule) % self.batch_size)

    def __iter__(self):
        return self

    def __next__(self):
        # If epoch exhausted, stop iterator (trainer will restart next epoch)
        if self._idx >= len(self._epoch_schedule):
            self._epoch += 1
            self._reset()
            raise StopIteration()

        SID = self._epoch_schedule[self._idx]
        embeddings_id = list(self.dataset.D[SID])

        # Get bag-level label
        Y = np.zeros((2,))
        if self.dataset.only_clinical:
            current_y = int(self.dataset._patient_labels.get(SID, 0))
            Y[current_y] = 1
        else:
            pid_row = self.dataset.clinical_dataframe.loc[
                self.dataset.clinical_dataframe['patient_id'] == SID]
            if len(pid_row) == 0:
                pid_row = self.dataset.clinical_dataframe.loc[
                    self.dataset.clinical_dataframe['SID'] == int(SID)]
            recurrence_label = (1 if pid_row['recurrence'].item() == 'Yes' else 0)
            Y[recurrence_label] = 1

        # Memory limitation of patches in one slide
        if not self.dataset.only_clinical:
            if len(embeddings_id) > self.max_instances:
                embeddings_id = random.sample(embeddings_id, self.max_instances)
            elif len(embeddings_id) < 4:
                embeddings_id.extend(embeddings_id)

        # Load tiles and build batch
        X = []
        region_info = []
        if self.dataset.only_clinical:
            for i in embeddings_id:
                x, clinical_data_id, region_info_id = self.dataset.__getitem__(i)
            X = None
        else:
            for i in embeddings_id:
                x, clinical_data_id, region_info_id = self.dataset.__getitem__(i)
                X.append(x)
                region_info.append(region_info_id)

        # Advance iterator
        self._idx += self.batch_size

        # Apply embedding augmentation (training only)
        if self.dataset.data_augmentation and not self.dataset.only_clinical:
            X_arr = np.array(X).astype('float32')
            # Gaussian noise injection (std=0.01)
            X_arr = X_arr + np.random.randn(*X_arr.shape).astype('float32') * 0.01
            # Feature dropout: randomly mask 10% of embedding dimensions
            mask = np.random.binomial(1, 0.9, X_arr.shape).astype('float32')
            X_arr = X_arr * mask
            X = X_arr

        # L2-normalize embeddings (improves pooling stability for high-dim embeddings)
        if self.dataset.l2_normalize and not self.dataset.only_clinical:
            X_arr = np.array(X).astype('float32')
            norms = np.linalg.norm(X_arr, axis=-1, keepdims=True)
            norms = np.maximum(norms, 1e-8)
            X_arr = X_arr / norms
            X = X_arr

        # only_clinical mode: X is None (no image embeddings) — return as-is
        if X is None:
            X_out = None
        else:
            X_out = np.array(X).astype('float32')

        return X_out, np.array(Y).astype('float32'), \
            np.array(clinical_data_id).astype('float32'), np.array(region_info).astype('int32')

    def _reset(self):
        """Build a balanced epoch schedule:
        - All minority-class patients (oversampled with replacement if needed)
        - Same number of majority-class patients (sampled without replacement,
          cycling across epochs to cover all majority patients over time)
        """
        # Determine which is minority / majority
        if self._n_pos <= self._n_neg:
            minority_list = list(self._pos_patients)
            majority_list = list(self._neg_patients)
        else:
            minority_list = list(self._neg_patients)
            majority_list = list(self._pos_patients)

        n_minority = len(minority_list)

        # All minority patients (with replacement if minority is empty, shouldn't happen)
        epoch_minor = list(minority_list)

        # Sample n_minority patients from majority (with replacement if majority < minority,
        # otherwise without replacement for diversity)
        if len(majority_list) >= n_minority:
            epoch_majority = random.sample(majority_list, n_minority)
        else:
            # Majority is actually smaller — oversample it too (edge case)
            epoch_majority = [random.choice(majority_list) for _ in range(n_minority)]

        # Combine and optionally shuffle
        self._epoch_schedule = epoch_minor + epoch_majority
        if self.shuffle:
            random.shuffle(self._epoch_schedule)

        self._idx = 0
