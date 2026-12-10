"""Analyze manifest and compute storage budget for 200-patient expansion."""
import re

# Parse essential manifest
patients_svs = {}
all_files = []
with open('D:/work/HistoPrognostics-main/gdc_manifest_essential.txt') as f:
    f.readline()
    for line in f:
        parts = line.strip().split('\t')
        if len(parts) >= 5:
            uuid, fname, md5, size_s, state = parts[:5]
            m = re.match(r'(TCGA-[A-Z0-9]{2}-[A-Z0-9]{4})', fname)
            if m:
                p = m.group(1)
                sz = int(size_s)
                if p not in patients_svs:
                    patients_svs[p] = []
                patients_svs[p].append({'uuid': uuid, 'file': fname, 'size': sz})
                all_files.append((uuid, fname, p, sz))

# Already downloaded
already = set()
with open('D:/work/HistoPrognostics-main/gdc_manifest_min.txt') as f:
    f.readline()
    for line in f:
        parts = line.strip().split('\t')
        if len(parts) >= 5 and parts[1].endswith('.svs'):
            m = re.match(r'(TCGA-[A-Z0-9]{2}-[A-Z0-9]{4})', parts[1])
            if m:
                already.add(m.group(1))

print(f"Essential manifest: {len(patients_svs)} unique patients")
print(f"Already downloaded: {len(already)} patients")
print(f"Already: {sorted(already)}")

# Select 200 patients: keep existing 10 + add 190 new
all_p = sorted(patients_svs.keys())
remaining = [p for p in all_p if p not in already]
selected_new = remaining[:190]
selected_all = sorted(list(already) + selected_new)

sel_svs_size = sum(sum(f['size'] for f in patients_svs[p]) for p in selected_all)
new_svs_size = sum(sum(f['size'] for f in patients_svs[p]) for p in selected_new)

# Count XMLs for selected
xml_for_selected = []
with open('D:/work/HistoPrognostics-main/gdc_manifest_essential.txt') as f:
    f.readline()
    for line in f:
        parts = line.strip().split('\t')
        if len(parts) >= 5 and parts[1].endswith('.xml'):
            m = re.match(r'(TCGA-[A-Z0-9]{2}-[A-Z0-9]{4})', parts[1])
            if m and m.group(1) in set(selected_all):
                xml_for_selected.append((parts[0], parts[1], int(parts[3])))

xml_count = len(xml_for_selected)
xml_size = sum(x[2] for x in xml_for_selected)

print(f"\nSelected: {len(selected_all)} patients ({len(already)} existing + {len(selected_new)} new)")
print(f"New SVS download:     {new_svs_size/1e9:.1f} GB")
print(f"All SVS total:        {sel_svs_size/1e9:.1f} GB")
print(f"Clinical XML:         {xml_count} files, {xml_size/1e6:.0f} MB")

print(f"\n=== Storage Budget on E: (891 GB free) ===")
print(f"Raw SVS (new):        ~{new_svs_size/1e9:.0f} GB")
print(f"Clinical XML:         ~{xml_size/1e6:.0f} MB")
est_tiles = len(selected_all) * 11000 * 50 / 1e9  # ~11K tiles, ~50KB each
print(f"Extracted tiles:      ~{est_tiles:.0f} GB")
est_emb = len(selected_all) * 11000 * 1024 * 4 / 1e9
print(f"Embeddings:           ~{est_emb:.1f} GB")
print(f"Models + results:     ~2 GB")
total_peak = new_svs_size/1e9 + xml_size/1e9 + est_tiles + 2
fits = "YES" if total_peak < 891 else "NO"
margin = 891 - total_peak
print(f"Peak storage:         ~{total_peak:.0f} GB")
print(f"E: drive free:        891 GB")
print(f"Fits on E:?           {fits} (margin: {margin:.0f} GB)")

# Generate the 200-patient manifest
print(f"\n=== Generating 200-patient manifest ===")
manifest_lines = ["id\tfilename\tmd5\tsize\tstate"]
with open('D:/work/HistoPrognostics-main/gdc_manifest_essential.txt') as f:
    header = f.readline()
    for line in f:
        parts = line.strip().split('\t')
        if len(parts) >= 5:
            fname = parts[1]
            m = re.match(r'(TCGA-[A-Z0-9]{2}-[A-Z0-9]{4})', fname)
            if m and m.group(1) in set(selected_new):
                manifest_lines.append(line.strip())

manifest_path = 'E:/TCGA-BRCA/gdc_manifest_200patients.txt'
with open(manifest_path, 'w') as f:
    f.write('\n'.join(manifest_lines) + '\n')
print(f"Manifest saved: {manifest_path}")
print(f"Total entries: {len(manifest_lines) - 1}")

# Also save patient list
with open('E:/TCGA-BRCA/selected_200_patients.txt', 'w') as f:
    for p in selected_all:
        f.write(p + '\n')
print(f"Patient list saved: E:/TCGA-BRCA/selected_200_patients.txt")
