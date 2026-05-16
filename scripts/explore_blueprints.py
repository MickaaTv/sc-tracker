import sys, io
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
sys.stderr = io.StringIO()
from scdatatools.forge import DataCoreBinary
dcb = DataCoreBinary('data/Game2.dcb')
sys.stderr = sys.__stderr__

# Map all resource type records: id -> displayName
resource_names = {}
for rec in dcb.records:
    fn = str(rec.filename).lower()
    if 'resourcetypedatabase' not in fn:
        continue
    p = rec.properties
    display = str(p.get('displayName', '') or '')
    desc = str(p.get('description', '') or '')
    resource_names[str(rec.id)] = display or desc or rec.name or ''

print(f"Total resource type records: {len(resource_names)}")
print("Sample (non-empty names):")
for gid, name in list(resource_names.items())[:20]:
    if name and name != '' and '@LOC_PLACEHOLDER' not in name:
        print(f"  {gid}: {name}")

# Now try to resolve the crafting ingredient GUIDs
target_guids = [
    '07570c9f-fdf6-4bca-a56b-c42809ec0e01',
    '86d00bd8-08f7-4231-b375-a609803fc46d',
    '48c7080a-bbef-43d2-901a-698321ed4340',
]
print("\nResolving crafting ingredient GUIDs:")
for gid in target_guids:
    name = resource_names.get(gid, 'NOT FOUND')
    print(f"  {gid}: {name}")
