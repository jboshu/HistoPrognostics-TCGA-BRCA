"""Phase-1 Cox-head trainer for NMIL (end-to-end survival training).

Design (MCAT-style epoch-level accumulation, batch_size=1 bags):
  * risk output eta = logit[1] - logit[0]  (reuses the 2-class head untouched)
  * each epoch: forward ALL train bags, keep graphs, stack etas,
    compute Efron partial likelihood over the whole train set, single backward+step
  * model selection: Harrell C-index on Val (criterion='cindex'), early stopping
  * final eval: Test C-index [bootstrap CI] + Cox HR/SD + KM median-cut log-rank

Self-contained: imports model/dataset from E:/work/HistoPrognostics-main/mil,
stats from surv_utils.py in this workspace. Does NOT touch train_nmil.py.
"""
import os
import sys
import json
import random
import numpy as np
import torch
from timeit import default_timer as timer

sys.path.insert(0, r'E:\work\HistoPrognostics-main\mil')   # noqa: E402

WS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WS)
from surv_utils import harrell_c_fast, c_index_bootstrap, coxph, logrank  # noqa: E402


def efron_negll_torch(eta, time, event):
    """Efron negative log partial likelihood (torch, autograd-friendly).
    eta: [n] risk scores with grad; time/event: 1-D float/int tensors."""
    order = torch.argsort(time, descending=True)
    t_s = time[order]; e_s = event[order]; eta_s = eta[order]
    eta_s = eta_s - eta_s.max().detach()              # shift-invariant, numeric stability
    expeta = torch.exp(eta_s)
    risk_sum = torch.cumsum(expeta, dim=0)
    nll = eta.new_zeros(())
    n_ev = 0
    i, n = 0, len(t_s)
    while i < n:
        if e_s[i] == 0:
            i += 1
            continue
        # group all subjects sharing this event time (events AND censored), so the
        # risk set includes censored patients still at risk at t
        j = i
        while j < n and t_s[j] == t_s[i]:
            j += 1
        ev_idx = [k for k in range(i, j) if e_s[k] == 1]
        d = len(ev_idx)
        if d == 0:
            i = j
            continue
        base = j - 1                                   # last index with t >= t_i
        tied_exp = expeta[ev_idx].sum()
        for k, idx in enumerate(ev_idx):
            frac = k / d
            denom = risk_sum[base] - frac * tied_exp
            nll = nll - (eta_s[idx] - torch.log(denom))
            n_ev += 1
        i = j
    return nll, n_ev


class CoxTrainer:

    def __init__(self, dir_out, network, id, surv_train_sids, surv_table,
                 lr=1e-3, weight_decay=0.01, grad_clip=1.0, max_instances=64,
                 data_augmentation=True, l2_normalize=True,
                 epochs=120, early_stop_patience=30, early_stop_min_epoch=60):
        self.dir_results = dir_out
        os.makedirs(self.dir_results, exist_ok=True)
        self.network = network
        self.id = id
        self.lr = lr
        self.weight_decay = weight_decay
        self.grad_clip = grad_clip
        self.max_instances = max_instances
        self.data_augmentation = data_augmentation
        self.l2_normalize = l2_normalize
        self.epochs = epochs
        self.patience = early_stop_patience
        self.min_epoch = early_stop_min_epoch
        # survival data for train patients (ordered)
        self.tr_sids = [s for s in surv_train_sids if s in surv_table]
        self.tr_time = torch.tensor([surv_table[s][0] for s in self.tr_sids], dtype=torch.float32).cuda()
        self.tr_event = torch.tensor([surv_table[s][1] for s in self.tr_sids], dtype=torch.float32).cuda()
        assert int(self.tr_event.sum()) > 0, 'no events in train survival set'
        self.opt = torch.optim.Adam(self.network.parameters(), lr=lr, weight_decay=weight_decay)
        from torch.optim.lr_scheduler import CosineAnnealingWarmRestarts
        self.sched = CosineAnnealingWarmRestarts(self.opt, T_0=20, T_mult=2, eta_min=1e-6)
        self.curve = {'train_nll': [], 'val_C': []}
        self.best_C = -1
        self.best_epoch = 0
        self.t0 = timer()

    # ---------------- bag forward (mirrors NMILDataGenerator sampling/aug) ----------------
    def forward_bag(self, dataset, sid, training):
        idxs = list(dataset.D[sid])
        if not dataset.only_clinical:
            if len(idxs) > self.max_instances:
                idxs = random.sample(idxs, self.max_instances)
            elif len(idxs) < 4:
                idxs = idxs + idxs
            X, RI = [], []
            for i in idxs:
                x, clin, ri = dataset.__getitem__(i)
                X.append(x); RI.append(ri)
            X = np.array(X).astype('float32')
            if training and self.data_augmentation:
                X = X + np.random.randn(*X.shape).astype('float32') * 0.01
                mask = np.random.binomial(1, 0.9, X.shape).astype('float32')
                X = X * mask
            if self.l2_normalize:
                norms = np.maximum(np.linalg.norm(X, axis=-1, keepdims=True), 1e-8)
                X = X / norms
            Xt = torch.tensor(X).cuda().float()
            RIt = torch.tensor(np.array(RI)).cuda().float()
        else:
            Xt = None
            x, clin, ri = dataset.__getitem__(idxs[0])
            RIt = torch.tensor(np.array(ri)).cuda().float()
        clint = torch.tensor(np.array(clin)).cuda().float()
        Yhat, _ = self.network(Xt, clint, RIt)
        return Yhat[1] - Yhat[0]

    def score_dataset(self, dataset, sids):
        self.network.eval()
        etas = []
        with torch.no_grad():
            for sid in sids:
                etas.append(float(self.forward_bag(dataset, sid, training=False)))
        return np.array(etas)

    # ---------------- main loop ----------------
    def train(self, ds_tr, ds_va, va_sids, surv_table, epochs=None):
        epochs = epochs or self.epochs
        self.network.cuda()
        va_sids = [s for s in va_sids if s in surv_table]
        va_time = np.array([surv_table[s][0] for s in va_sids], float)
        va_event = np.array([surv_table[s][1] for s in va_sids], int)
        print(f'[COX] train n={len(self.tr_sids)} events={int(self.tr_event.sum())} | '
              f'val n={len(va_sids)} events={int(va_event.sum())}')
        for ep in range(epochs):
            self.network.train()
            self.opt.zero_grad()
            etas = [self.forward_bag(ds_tr, sid, training=True) for sid in self.tr_sids]
            eta = torch.stack(etas)
            nll, n_ev = efron_negll_torch(eta, self.tr_time, self.tr_event)
            loss = nll / max(n_ev, 1)
            loss.backward()
            if self.grad_clip > 0:
                torch.nn.utils.clip_grad_norm_(self.network.parameters(), max_norm=self.grad_clip)
            self.opt.step()
            self.sched.step()
            # validation C-index
            va_eta = self.score_dataset(ds_va, va_sids)
            valC = harrell_c_fast(va_time, va_event, va_eta)
            self.curve['train_nll'].append(float(loss.detach().cpu()))
            self.curve['val_C'].append(float(valC))
            improved = ''
            if (ep + 1) > 5 and valC > self.best_C:
                self.best_C = valC
                self.best_epoch = ep + 1
                torch.save(self.network, self.dir_results + self.id + 'network_weights_best.pth')
                improved = ' *best*'
            print(f'[COX] epoch {ep+1}/{epochs} nll={float(loss.detach()):.4f} valC={valC:.3f} '
                  f'bestC={self.best_C:.3f}@{self.best_epoch} ET={timer()-self.t0:.0f}s{improved}')
            with open(self.dir_results + self.id + 'cox_curve.json', 'w') as f:
                json.dump(self.curve, f)
            # early stopping
            if (ep + 1 >= self.best_epoch + self.patience) and (ep + 1 >= self.min_epoch):
                print(f'[COX] early stop at epoch {ep+1}')
                break
        # reload best
        best_path = self.dir_results + self.id + 'network_weights_best.pth'
        if os.path.isfile(best_path):
            self.network = torch.load(best_path, weights_only=False)
            self.network.cuda()
        else:
            print('[COX][WARNING] no best checkpoint (diverged?), keeping final weights')
        return va_sids, va_time, va_event

    # ---------------- final evaluation ----------------
    def evaluate(self, ds_te, te_sids, surv_table, va_sids=None, va_eta=None):
        te_sids = [s for s in te_sids if s in surv_table]
        te_eta = self.score_dataset(ds_te, te_sids)
        te_time = np.array([surv_table[s][0] for s in te_sids], float)
        te_event = np.array([surv_table[s][1] for s in te_sids], int)
        out = {'best_epoch': self.best_epoch, 'valC_best': self.best_C,
               'n_test': len(te_sids), 'test_events': int(te_event.sum())}
        for name, (s, t, e) in [('Test', (te_eta, te_time, te_event))]:
            ss = (s - s.mean()) / s.std()
            c, lo, hi = c_index_bootstrap(t, e, ss, n_boot=1500)
            fit = coxph(ss, t, e)
            med = float(np.median(s)); hg = s > med
            chi2, p_lr = logrank(t[hg], e[hg], t[~hg], e[~hg])
            out[name] = dict(C=float(c), C_lo=float(lo), C_hi=float(hi),
                             HR=float(fit['HR'][0]), HR_lo=float(fit['ci_lo'][0]),
                             HR_hi=float(fit['ci_hi'][0]), p=float(fit['p'][0]),
                             km_chi2=float(chi2), km_p=float(p_lr),
                             n_high=int(hg.sum()), ev_high=int(e[hg].sum()),
                             n_low=int((~hg).sum()), ev_low=int(e[~hg].sum()))
            print(f'[COX][{name}] C={c:.3f} [{lo:.3f},{hi:.3f}] HR/SD={fit["HR"][0]:.2f} '
                  f'p={fit["p"][0]:.4f} KM p={p_lr:.4f}')
        # save per-patient predictions
        import csv
        with open(self.dir_results + self.id + 'cox_test_predictions.csv', 'w', newline='') as f:
            w = csv.writer(f)
            w.writerow(['SID', 'eta', 'time', 'event'])
            for s, eta, t, e in zip(te_sids, te_eta, te_time, te_event):
                w.writerow([s, f'{eta:.6f}', f'{t:.0f}', int(e)])
        with open(self.dir_results + self.id + 'cox_best_metrics.json', 'w') as f:
            json.dump(out, f, indent=2)
        return out
