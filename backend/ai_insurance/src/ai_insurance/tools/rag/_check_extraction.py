import json
from pathlib import Path
import fitz

out_dir = Path('extracted_text')
for json_path in sorted(out_dir.glob('*.json')):
    data = json.loads(json_path.read_text(encoding='utf-8'))
    pdf_rel = Path(data['pdf'])
    pdf_path = (Path('.') / pdf_rel).resolve()

    doc = fitz.open(pdf_path)
    pdf_pages = doc.page_count

    extracted_pages = data.get('pages', [])
    n_extracted = len(extracted_pages)

    short_pages = [p.get('page') for p in extracted_pages if len((p.get('text') or '').strip()) < 20]
    empty_pages = [p.get('page') for p in extracted_pages if len((p.get('text') or '').strip()) == 0]

    sources = {}
    for p in extracted_pages:
        src = p.get('source', '?')
        sources[src] = sources.get(src, 0) + 1

    print(json_path.name)
    print('  PDF pages:', pdf_pages, '| Extracted pages:', n_extracted)
    print('  method:', data.get('method'), '| dpi:', data.get('dpi'), '| total_chars:', data.get('total_chars'))
    print('  ocr_pages:', data.get('ocr_pages'), '| sources:', sources)
    print('  short(<20 chars):', len(short_pages), short_pages[:20])
    print('  empty:', len(empty_pages), empty_pages[:20])
    if pdf_pages != n_extracted:
        print('  WARNING: page count mismatch')
