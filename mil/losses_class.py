import torch
import torch.nn.functional as F


class FocalTverskyLoss(torch.nn.Module):
    def __init__(self, alpha, beta, gamma, class_weight=1.0):
        super(FocalTverskyLoss, self).__init__()
        self.alpha = alpha
        self.beta = beta
        self.gamma = gamma
        self.class_weight = class_weight  # multiplier on FN term (penalize missed positives)

    def forward(self, inputs, targets, epsilon=1e-3):
        # comment out if your model contains a sigmoid or equivalent activation layer
        inputs = torch.sigmoid(inputs)

        # flatten label and prediction tensors
        inputs = inputs.view(-1)
        targets = targets.view(-1)

        # True Positives, False Positives & False Negatives
        TP = (inputs * targets).sum()
        FP = ((1 - targets) * inputs).sum()
        FN = (targets * (1 - inputs)).sum()

        # class_weight on FN: for rare events, set class_weight = n_neg/n_pos
        # to penalize missed positives more than false alarms
        Tversky = (TP + epsilon) / (TP + self.alpha * FP + self.beta * self.class_weight * FN + epsilon)
        FocalTversky = (1 - Tversky) ** self.gamma

        return FocalTversky


class FocalLoss(torch.nn.Module):
    """Binary Focal Loss for imbalanced classification.

    Down-weights well-classified examples and focuses on hard, misclassified ones.
    alpha: weight of positive class (set > 0.5 to emphasize minority class).
    gamma: focusing parameter; higher = more focus on hard examples.
    """
    def __init__(self, alpha=0.75, gamma=2.0):
        super().__init__()
        self.alpha = alpha
        self.gamma = gamma

    def forward(self, inputs, targets):
        # Apply sigmoid (inputs are raw logits)
        probs = torch.sigmoid(inputs).view(-1)
        targets = targets.view(-1).float()

        # Binary cross entropy without reduction
        bce = F.binary_cross_entropy(probs, targets, reduction='none')

        # p_t = probability of correct class
        p_t = torch.where(targets == 1, probs, 1 - probs)

        # alpha_t = weight of correct class
        alpha_t = torch.where(targets == 1, self.alpha, 1 - self.alpha)

        # Focal modulation: (1 - p_t)^gamma
        focal_weight = (1 - p_t) ** self.gamma

        loss = alpha_t * focal_weight * bce
        return loss.mean()
