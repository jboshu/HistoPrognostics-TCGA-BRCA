"""Serial chain runner for the 800-patient experiment resume.

Runs exp800_baseline to completion first, then exp800_ba_crit -- strictly
serial, never concurrent, so the two trainings never contend for GPU VRAM
(the failure mode that silently killed the earlier 3-way concurrent run).

Each experiment is launched via _rerun_exp.py inside the ROCm venv. Because
main_nmil.py now skips folds that already have a valid <fold>_best_metrics.json,
a relaunch resumes from the first unfinished fold instead of retraining. Each
experiment is wrapped in a bounded retry loop: if the child is silently killed
again, it auto-restarts and continues from the next unfinished fold, up to
MAX_ATTEMPTS times (no infinite loop).

Runs as a single background process. Point stdout/stderr at a log file when
launching, e.g.:
    Start-Process <venv-python> _rerun_serial.py -RedirectStandardOutput _rerun_serial.out.log

Usage:
    E:\\work\\HistoPrognostics-main\\.venv_rocm\\Scripts\\python.exe _rerun_serial.py
"""
import os
import sys
import time
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, r'K:\TCGA-BRCA\mil')
import run_800patient_experiments as R  # noqa: E402

PYTHON = R.PYTHON
RERUN = os.path.join(HERE, '_rerun_exp.py')

# Strictly serial order: experiment 1 must fully finish before experiment 2 starts.
CHAIN = ['exp800_baseline', 'exp800_ba_crit']
MAX_ATTEMPTS = 3
N_FOLDS = 5


def log(msg):
    print('[SERIAL ' + time.strftime('%Y-%m-%d %H:%M:%S') + '] ' + msg, flush=True)


def is_done(name):
    """An experiment is complete only when all 5 folds have a valid
    best_metrics.json AND the end-of-run aggregate marker was written."""
    exp_dir = os.path.join(R.DIR_RESULTS, name)
    if not R.is_experiment_complete(exp_dir, n_folds=N_FOLDS):
        return False
    return os.path.isfile(os.path.join(exp_dir, 'method_metrics.txt'))


def run_one(name):
    if is_done(name):
        log('SKIP ' + name + ': already complete (5 folds + method_metrics.txt)')
        return True
    for attempt in range(1, MAX_ATTEMPTS + 1):
        log('START ' + name + ' attempt ' + str(attempt) + '/' + str(MAX_ATTEMPTS))
        proc = subprocess.run([PYTHON, RERUN, name])
        log(name + ' attempt ' + str(attempt) + ' returned rc=' + str(proc.returncode))
        if is_done(name):
            log('DONE ' + name + ': verified complete (all folds + method_metrics.txt)')
            return True
        log(name + ' NOT complete after attempt ' + str(attempt)
            + ' (likely killed mid-fold); will resume from next unfinished fold')
        time.sleep(10)
    log('GIVE UP ' + name + ' after ' + str(MAX_ATTEMPTS) + ' attempts')
    return False


def main():
    log('Serial chain started: ' + ' -> '.join(CHAIN))
    log('Python: ' + PYTHON)
    log('Results root: ' + R.DIR_RESULTS)
    # exp800_full already finished before this chain started, so no queue wait
    # is needed; if it were still running we would poll here before proceeding.
    for name in CHAIN:
        ok = run_one(name)
        if not ok:
            log('ABORT chain: ' + name + ' failed; not starting downstream experiments')
            sys.exit(1)
    log('Serial chain COMPLETE: ' + ' -> '.join(CHAIN))


if __name__ == '__main__':
    main()
