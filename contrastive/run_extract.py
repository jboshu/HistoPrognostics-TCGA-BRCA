"""Launcher: set HF mirror env then run extraction as subprocess."""
import os, sys, subprocess

os.environ['HF_ENDPOINT'] = 'https://hf-mirror.com'

args = [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)),
    'extract_foundation_embeddings.py')] + sys.argv[1:]

print(f"Running: {' '.join(args)}")
print(f"HF_ENDPOINT = {os.environ.get('HF_ENDPOINT', 'not set')}")

proc = subprocess.run(args, env=os.environ)
sys.exit(proc.returncode)
