"""Synthetic operator labels, not independent listener-quality validation."""
import json
from pathlib import Path
from uuid import uuid4
import httpx

CASES = [
    ('calming peaceful meditation', {'Still Water', 'After the Rain', 'Blue Hour', 'Slow Bloom'}),
    ('sleep and relaxation', {'Still Water', 'After the Rain', 'Blue Hour', 'Slow Bloom'}),
    ('gym workout motivation', {'Neon Current', 'Night Runner', 'Pulse Forward', 'Violet Storm'}),
    ('running exercise', {'Neon Current', 'Night Runner', 'Pulse Forward', 'Violet Storm'}),
    ('happy upbeat party', {'Open Sky', 'Golden Motion', 'Neon Current', 'Pulse Forward'}),
    ('focus study coding', {'Paper Lanterns', 'Distant Lights', 'Open Sky', 'Golden Motion'}),
    ('rainy midnight drive', {'After the Rain', 'Blue Hour', 'Paper Lanterns', 'Distant Lights'}),
    ('sad melancholy music', {'Still Water', 'After the Rain', 'Blue Hour'}),
    ('angry intense powerful', {'Night Runner', 'Pulse Forward', 'Violet Storm'}),
]

with httpx.Client(base_url='http://127.0.0.1:4173/api', timeout=40) as client:
    token = client.post('/auth/login', json={'email': f'evaluation-{uuid4().hex}@waveform.local'}).json()['access_token']
    rows = []
    for query, relevant in CASES:
        response = client.post('/aura/play', json={'text': query, 'consent': True}, headers={'Authorization': 'Bearer '+token})
        response.raise_for_status()
        top = [track['title'] for track in response.json()['queue'][:3]]
        rows.append({'query': query, 'relevant_labels': sorted(relevant), 'top_3': top, 'precision_at_3': sum(title in relevant for title in top)/3})
    result = {'dataset': 'nine fixed synthetic queries; hand-labeled generated catalog; cold-start profile; no playback history', 'limitations': 'Labels were authored with knowledge of catalog and parser. This is a reproducible smoke evaluation, not independent human relevance or a production-quality benchmark. Popularity can change with demo usage.', 'mean_precision_at_3': sum(row['precision_at_3'] for row in rows)/len(rows), 'rows': rows}
    Path('docs/artifacts/phase-5-evaluation.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(result, indent=2))
