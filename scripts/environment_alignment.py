"""Validate evidence for scene-setting restoration; never infer artistic quality."""
FIELDS = ('objects', 'layout', 'proportions', 'materials', 'lighting')
def validate_alignment(rows, hashes, inspected_inputs):
    if not isinstance(rows, dict):
        raise ValueError('missing reference_alignment')
    for field in FIELDS:
        row = rows.get(field)
        if not isinstance(row, dict) or row.get('status') != 'pass':
            raise ValueError('restoration not verified: ' + field)
        if any(not isinstance(row.get(k), str) or not row[k].strip() for k in ('method', 'finding')):
            raise ValueError('missing actual comparison: ' + field)
        evidence = row.get('evidence')
        if not isinstance(evidence, list) or not evidence or any(k not in hashes or k in inspected_inputs for k in evidence):
            raise ValueError('missing independent registered QA evidence: ' + field)
    return {'scope': 'evidence protocol only; actual reference/render comparison remains required'}
