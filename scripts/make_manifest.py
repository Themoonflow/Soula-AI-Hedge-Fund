"""Write data_manifest/manifest.json: sha256, rows and date range of every input file, so others can confirm they hold the same data version."""
import sys, json, hashlib, datetime as dt
from pathlib import Path
import pandas as pd
data = Path(sys.argv[1]); out = Path(__file__).resolve().parents[1] / 'data_manifest' / 'manifest.json'
files = []
for p in sorted(data.glob('*.csv')):
    d = pd.read_csv(p, index_col=0)
    files.append(dict(file=p.name, sha256=hashlib.sha256(p.read_bytes()).hexdigest(), rows=len(d), first=str(d.index[0]), last=str(d.index[-1]),
                      columns=list(d.columns), source='https://query1.finance.yahoo.com/v8/finance/chart/<ticker>?period1=0&period2=9999999999&interval=1d&events=div,split'))
man = dict(version=sys.argv[2] if len(sys.argv) > 2 else dt.date.today().isoformat(), retrieved_utc=sys.argv[3] if len(sys.argv) > 3 else None,
           note='Raw files are not redistributed (Yahoo terms). Re-download with scripts/fetch.py; Yahoo revises adjusted prices, so checksums identify the exact vintage.',
           files=files)
out.write_text(json.dumps(man, indent=1)); print(len(files), 'files ->', out)
