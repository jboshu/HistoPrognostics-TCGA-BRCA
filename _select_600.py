"""Select 600 additional patients from essential manifest and create download manifest."""
import re

# Read already-selected 200 patients
with open(r'E:\TCGA-BRCA\selected_200_patients.txt') as f:
    selected_200 = set(l.strip() for l in f if l.strip())

# Parse essential manifest
patients_svs = {}
with open(r'D:\work\HistoPrognostics-main\gdc_manifest_essential.txt') as f:
    f.readline()
    for line in f:
        parts = line.strip().split('\t')
        if len(parts) >= 5 and parts[1].endswith('.svs'):
            m = re.match(r'(TCGA-[A-Z0-9]{2}-[A-Z0-9]{4})', parts[1])
            if m:
                p = m.group(1)
                if p not in patients_svs:
                    patients_svs[p] = []
                patients_svs[p].append(line.strip())

# Find remaining patients
remaining = sorted([p for p in patients_svs if p not in selected_200])
print(f"Remaining patients in essential manifest: {len(remaining)}")

# Select 600
selected_600 = remaining[:600]
print(f"Selected 600 additional patients")

# Calculate size
total_size = 0
manifest_lines = ["id\tfilename\tmd5\tsize\tstate"]
for p in selected_600:
    for entry in patients_svs[p]:
        manifest_lines.append(entry)
        total_size += int(entry.split('\t')[3])

print(f"Total entries: {len(manifest_lines) - 1}")
print(f"Total size: {total_size/1e9:.1f} GB")

# Save manifest
with open(r'E:\TCGA-BRCA\gdc_manifest_600more.txt', 'w') as f:
    f.write('\n'.join(manifest_lines) + '\n')
print(f"Manifest saved: E:\\TCGA-BRCA\\gdc_manifest_600more.txt")

# Save patient list
with open(r'E:\TCGA-BRCA\selected_600more_patients.txt', 'w') as f:
    for p in selected_600:
        f.write(p + '\n')

# Also find clinical XML for these 600 in full manifest
xml_entries = []
with open(r'D:\work\HistoPrognostics-main\gdc_manifest.2026-06-12.153437.txt') as f:
    f.readline()
    for line in f:
        parts = line.strip().split('\t')
        if len(parts) >= 5 and parts[1].endswith('.xml'):
            m = re.search(r'(TCGA-[A-Z0-9]{2}-[A-Z0-9]{4})', parts[1])
            if m and m.group(1) in set(selected_600):
                xml_entries.append(line.strip())

xml_size = sum(int(e.split('\t')[3]) for e in xml_entries)
with open(r'E:\TCGA-BRCA\gdc_manifest_600more_xml.txt', 'w') as f:
    f.write('id\tfilename\tmd5\tsize\tstate\n')
    for e in xml_entries:
        f.write(e + '\n')
print(f"Clinical XML: {len(xml_entries)} entries ({xml_size/1e6:.0f} MB)")
