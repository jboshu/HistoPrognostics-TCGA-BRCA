"""Quick launcher: set HF mirror env then run extraction."""
import os, sys
os.environ['HF_ENDPOINT'] = 'https://hf-mirror.com'

# Now run the extraction script
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
    'extract_foundation_embeddings.py'), encoding='utf-8').read())
