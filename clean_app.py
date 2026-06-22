
path = 'app.py'

with open(path, 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Find the start index (first line starting with 'from flask import')
start_index = 0
for i, line in enumerate(lines):
    if line.startswith('from flask import Flask'):
        start_index = i
        break

if start_index > 0:
    new_lines = lines[start_index:]
    with open(path, 'w', encoding='utf-8') as f:
        f.writelines(new_lines)
    print(f"Cleaned {start_index} lines.")
else:
    print("No header found or file already clean.")
