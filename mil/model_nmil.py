import torch


class NMILArchitecture(torch.nn.Module):

    def __init__(self, classes, aggregation, only_images, only_clinical, clinical_classes, neurons_1, neurons_2,
                 neurons_3, neurons_att_1, neurons_att_2, dropout_rate, attention_heads=4,
                 classifier_mode='deep'):
        super(NMILArchitecture, self).__init__()

        self.classes = classes
        self.only_images = only_images
        self.only_clinical = only_clinical
        self.nClasses = len(classes)

        self.neurons_1 = neurons_1
        self.neurons_2 = neurons_2
        self.neurons_3 = neurons_3
        self.neurons_att_1 = neurons_att_1
        self.neurons_att_2 = neurons_att_2
        self.dropout_rate = dropout_rate
        self.aggregation = aggregation
        self.attention_heads = attention_heads
        self.classifier_mode = classifier_mode

        # Save original embedding dim before potential modification (multimodal branch adds clinical features)
        self.emb_dim = neurons_1

        # For multimodal, extend input dimension
        if not self.only_images and not self.only_clinical:
            self.neurons_1 = self.neurons_1 + len(clinical_classes)

        # Determine classifier input dimension
        if self.only_clinical:
            cls_input = len(clinical_classes)
        else:
            cls_input = self.neurons_1

        # Build classifier based on mode
        self.classifier = self._build_classifier(cls_input)
        n_params = sum(p.numel() for p in self.classifier.parameters())
        print(f'[INFO] Classifier mode={classifier_mode}, params={n_params:,}')

        # MIL aggregation
        self.milAggregation = MILAggregation(aggregation=aggregation, L=self.neurons_att_1, D=self.neurons_att_2,
                                             n_heads=self.attention_heads)

        # Tile-level classifier (lightweight 2-layer MLP for weakly-supervised tile classification)
        # Uses the same embedding space as the bag-level classifier (no separate feature extraction)
        self.tile_classifier = torch.nn.Sequential(
            torch.nn.Linear(self.emb_dim, 256),
            torch.nn.ReLU(),
            torch.nn.Dropout(self.dropout_rate),
            torch.nn.Linear(256, self.nClasses),
        )

    def _build_classifier(self, input_dim):
        """Build classifier based on complexity mode.

        'linear':  input → output (~2K params, matches linear probe)
        'shallow': input → hidden → output (2-layer MLP)
        'deep':    input → hidden1 → hidden2 → output (3-layer MLP, original)
        """
        if self.classifier_mode == 'linear':
            return torch.nn.Sequential(
                torch.nn.Linear(input_dim, self.nClasses),
            )
        elif self.classifier_mode == 'shallow':
            return torch.nn.Sequential(
                torch.nn.Linear(input_dim, self.neurons_2),
                torch.nn.ReLU(),
                torch.nn.Dropout(self.dropout_rate),
                torch.nn.Linear(self.neurons_2, self.nClasses),
            )
        else:  # 'deep' (default)
            return torch.nn.Sequential(
                torch.nn.Linear(input_dim, self.neurons_2),
                torch.nn.ReLU(),
                torch.nn.Dropout(self.dropout_rate),
                torch.nn.Linear(self.neurons_2, self.neurons_3),
                torch.nn.ReLU(),
                torch.nn.Dropout(self.dropout_rate),
                torch.nn.Linear(self.neurons_3, self.nClasses),
            )

    def forward(self, features, clinical_data, region_info):

        if self.only_clinical:

            global_classification = self.classifier(clinical_data)

            return global_classification, None

        else:

            if self.aggregation == 'attentionMIL':

                instance_classification = []
                region_embeddings_list = []
                for region_id in torch.unique(region_info).tolist():
                    region_features = features[torch.where(region_info == region_id, True, False)]
                    if len(region_features) == 0:
                        continue  # defensive: skip empty regions
                    if len(region_features) == 1:
                        region_embeddings_list.append(torch.squeeze(region_features, dim=0))
                        A_V = self.milAggregation.attentionModule.attention_V(region_features)  # Attention
                        A_U = self.milAggregation.attentionModule.attention_U(region_features)  # Gate
                        w_logits = self.milAggregation.attentionModule.attention_weights(A_V * A_U)  # Probabilities - softmax over instances
                        instance_classification.append(w_logits)
                        continue
                    embedding_reg, w_reg = self.milAggregation(torch.squeeze(region_features))
                    instance_classification.append(w_reg)
                    region_embeddings_list.append(embedding_reg)

                if len(region_embeddings_list) == 1:
                    embedding = region_embeddings_list[0]
                    patch_classification = instance_classification[0]
                else:
                    embedding, w = self.milAggregation(torch.squeeze(torch.stack(region_embeddings_list)))
                    patch_classification = torch.cat(instance_classification, dim=0)

                if self.only_images:
                    global_classification = self.classifier(embedding)
                else:
                    global_classification = self.classifier(torch.cat((embedding, clinical_data), 0))

            elif self.aggregation == 'improved_attention':

                instance_classification = []
                region_embeddings_list = []
                for region_id in torch.unique(region_info).tolist():
                    region_features = features[torch.where(region_info == region_id, True, False)]
                    if len(region_features) == 0:
                        continue  # defensive: skip empty regions
                    if len(region_features) == 1:
                        # Single instance: call module directly (softmax of 1 element = 1.0)
                        region_embeddings_list.append(torch.squeeze(region_features, dim=0))
                        _, w_single = self.milAggregation.attentionModule(region_features)
                        instance_classification.append(w_single)
                        continue
                    embedding_reg, w_reg = self.milAggregation(torch.squeeze(region_features))
                    instance_classification.append(w_reg)
                    region_embeddings_list.append(embedding_reg)

                if len(region_embeddings_list) == 1:
                    embedding = region_embeddings_list[0]
                    patch_classification = instance_classification[0]
                else:
                    embedding, w = self.milAggregation(torch.squeeze(torch.stack(region_embeddings_list)))
                    patch_classification = torch.cat(instance_classification, dim=0)

                if self.only_images:
                    global_classification = self.classifier(embedding)
                else:
                    global_classification = self.classifier(torch.cat((embedding, clinical_data), 0))

            elif self.aggregation in ['mean', 'max']:
                embedding = self.milAggregation(torch.squeeze(features))
                if self.only_images:
                    global_classification = self.classifier(embedding)
                else:
                    global_classification = self.classifier(torch.cat((embedding,clinical_data), 0))
                # Use tile_classifier (input dim = original emb_dim) so this works in
                # multimodal mode too, where self.classifier expects emb_dim + n_clinical
                patch_classification = torch.softmax(self.tile_classifier(torch.squeeze(features)), 1)

            return global_classification, patch_classification

    def forward_tile_level(self, features):
        """Run tile-level classification on raw tile features.

        Args:
            features: Raw tile embeddings of shape [n_tiles, emb_dim].

        Returns:
            Tile-level logits of shape [n_tiles, nClasses].
        """
        return self.tile_classifier(features)


class MILAggregation(torch.nn.Module):
    def __init__(self, aggregation, L, D, n_heads=4):
        super(MILAggregation, self).__init__()

        self.aggregation = aggregation
        self.L = L
        self.D = D

        if self.aggregation == 'attentionMIL':
            self.attentionModule = attentionMIL(self.L, self.D, 1)
        elif self.aggregation == 'improved_attention':
            self.attentionModule = ImprovedAttentionMIL(L=self.L, D=256, n_heads=n_heads)

    def forward(self, feats):

        if self.aggregation == 'max':
            embedding = torch.max(feats, dim=0)[0]
            return embedding
        elif self.aggregation == 'mean':
            embedding = torch.mean(feats, dim=0)
            return embedding
        elif self.aggregation == 'attentionMIL':
            # Attention embedding from Ilse et al. (2018) for MIL. It only works at the binary scenario at instance-level
            embedding, w_logits = self.attentionModule(feats)
            return embedding, torch.softmax(w_logits, dim=0)
        elif self.aggregation == 'improved_attention':
            # Multi-head attention with residual; attention weights are already softmaxed per head
            embedding, att_weights = self.attentionModule(feats)
            return embedding, att_weights


class attentionMIL(torch.nn.Module):
    def __init__(self, L, D, K):
        super(attentionMIL, self).__init__()

        # Attention embedding from Ilse et al. (2018) for MIL. It only works at the binary scenario.

        self.L = L
        self.D = D
        self.K = K
        self.attention_V = torch.nn.Sequential(
            torch.nn.Linear(self.L, self.D),
            torch.nn.Tanh()
        )
        self.attention_U = torch.nn.Sequential(
            torch.nn.Linear(self.L, self.D),
            torch.nn.Sigmoid()
        )
        self.attention_weights = torch.nn.Linear(self.D, self.K)

    def forward(self, feats):
        # Attention weights computation
        A_V = self.attention_V(feats)  # Attention
        A_U = self.attention_U(feats)  # Gate
        w_logits = self.attention_weights(A_V * A_U)  # Probabilities - softmax over instances

        # Weighted average computation per class
        feats = torch.transpose(feats, 1, 0)
        embedding = torch.squeeze(torch.mm(feats, torch.softmax(w_logits, dim=0)))  # KxL

        return embedding, w_logits


class ImprovedAttentionMIL(torch.nn.Module):
    """Multi-head attention MIL with deeper attention network, LayerNorm, and residual connection.

    Improvements over Ilse et al. (2018) gated attention:
    - Multi-head attention (n_heads, default=4) for richer representation
    - 2-layer attention network with ReLU + LayerNorm instead of tanh/sigmoid gating
    - LayerNorm after the attention-weighted sum for training stability
    - Residual connection from mean-pooled features for better gradient flow

    Returns the same format as attentionMIL: (embedding [L], attention_weights [n_tiles]).
    """

    def __init__(self, L=1024, D=256, n_heads=4, dropout=0.1):
        super(ImprovedAttentionMIL, self).__init__()

        self.L = L
        self.D = D
        self.n_heads = n_heads

        # Per-head projection: L -> D
        self.head_projections = torch.nn.ModuleList([
            torch.nn.Linear(L, D) for _ in range(n_heads)
        ])

        # Per-head attention scoring: 2-layer network (D -> D -> 1) with ReLU + LayerNorm
        self.head_attention = torch.nn.ModuleList([
            torch.nn.Sequential(
                torch.nn.Linear(D, D),
                torch.nn.ReLU(),
                torch.nn.LayerNorm(D),
                torch.nn.Linear(D, 1)
            ) for _ in range(n_heads)
        ])

        # Output projection: D*n_heads -> L with LayerNorm + Dropout
        self.output_projection = torch.nn.Sequential(
            torch.nn.Linear(D * n_heads, L),
            torch.nn.LayerNorm(L),
            torch.nn.Dropout(dropout)
        )

        # ReZero-style initialization: zero the output projection so that at init
        # attention_output == 0 and embedding == mean_pool exactly (the known-stable
        # configuration). Without this, LayerNorm rescales random init noise to unit
        # variance, overwhelming the mean-pool signal (~30x) and causing NaN divergence.
        torch.nn.init.zeros_(self.output_projection[0].weight)
        torch.nn.init.zeros_(self.output_projection[0].bias)
        # Uniform attention at init (all scores equal -> softmax = 1/n_tiles)
        for h in range(n_heads):
            torch.nn.init.zeros_(self.head_attention[h][3].weight)
            torch.nn.init.zeros_(self.head_attention[h][3].bias)

    def forward(self, features):
        # features: [n_tiles, L]
        head_outputs = []
        all_attention_weights = []

        # Residual: mean-pooled features (helps gradient flow when attention is poor)
        mean_pool = torch.mean(features, dim=0)  # [L]

        for h in range(self.n_heads):
            # Project to D dimensions
            h_feats = self.head_projections[h](features)  # [n_tiles, D]

            # Compute attention scores with 2-layer network
            scores = self.head_attention[h](h_feats)  # [n_tiles, 1]
            weights = torch.softmax(scores, dim=0)  # [n_tiles, 1]

            # Attention-weighted sum of projected features
            weighted = torch.sum(h_feats * weights, dim=0)  # [D]
            head_outputs.append(weighted)
            all_attention_weights.append(weights.squeeze(1))  # [n_tiles]

        # Concatenate all heads: [D * n_heads]
        concat = torch.cat(head_outputs, dim=0)

        # Project back to L with LayerNorm
        attention_output = self.output_projection(concat)  # [L]

        # Residual connection from mean pool
        embedding = attention_output + mean_pool  # [L]

        # Average attention weights across heads for interpretability
        attention_weights = torch.stack(all_attention_weights, dim=0).mean(dim=0)  # [n_tiles]

        return embedding, attention_weights