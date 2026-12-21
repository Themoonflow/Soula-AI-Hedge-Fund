"""Omega 3 operational safeguards: the kill switch and the hash-chained journal.

Adapted from the design of virattt/ai-hedge-fund (MIT licence), hedge_fund/paper/ledger.py.

Kill switch: ledger/control.json, {"halted": true, "reason": "...", "set_utc": "..."}. omega.live and
scripts/weekly.py read it FIRST and refuse to produce an order ticket while it is set, so no caller can
trade a halted fund by forgetting to look. Set it by hand, or with:
    python3 -m omega.control halt "reason"      python3 -m omega.control resume      python3 -m omega.control status
Nothing in the code ever clears it. Only the owner resumes.

Journal: ledger/journal.jsonl, one JSON record per weekly run. Each record carries the SHA-256 of the record
before it and of the ledger files it was computed from (fills.csv, cash_flows.csv), so a deleted, reordered
or edited record, or a silently edited fill, breaks the chain. `python3 -m omega.control verify` checks it.
"""
import hashlib, json, sys, datetime as dt
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / 'ledger'


def _now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')


def control_path(ledger=LEDGER):
    return Path(ledger) / 'control.json'


def halted(ledger=LEDGER):
    """The halt reason, or None when the fund may trade."""
    p = control_path(ledger)
    if not p.exists():
        return None
    c = json.loads(p.read_text())
    return (c.get('reason') or 'halted (no reason given)') if c.get('halted') else None


def set_halt(reason, ledger=LEDGER):
    Path(ledger).mkdir(parents=True, exist_ok=True)
    control_path(ledger).write_text(json.dumps({'halted': True, 'reason': reason, 'set_utc': _now()}, indent=2))


def resume(ledger=LEDGER):
    Path(ledger).mkdir(parents=True, exist_ok=True)
    control_path(ledger).write_text(json.dumps({'halted': False, 'reason': '', 'set_utc': _now()}, indent=2))


def file_sha(p):
    p = Path(p)
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None


def _digest(rec):
    body = {k: v for k, v in rec.items() if k != 'hash'}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def journal_records(ledger=LEDGER):
    p = Path(ledger) / 'journal.jsonl'
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()] if p.exists() else []


def verify(ledger=LEDGER):
    """Raise ValueError at the first broken link; return the number of records otherwise."""
    prev = None
    for i, r in enumerate(journal_records(ledger)):
        if r.get('prev_hash') != prev:
            raise ValueError(f'journal chain broken at record {i} ({r.get("run_utc")})')
        if r.get('hash') != _digest(r):
            raise ValueError(f'journal record {i} ({r.get("run_utc")}) was altered after it was written')
        prev = r['hash']
    return i + 1 if prev else 0


def append(entry, ledger=LEDGER):
    """Append one record after verifying the existing chain. Returns the record written."""
    verify(ledger)
    recs = journal_records(ledger)
    rec = dict(entry, run_utc=entry.get('run_utc') or _now(), prev_hash=recs[-1]['hash'] if recs else None,
               fills_sha256=file_sha(Path(ledger) / 'fills.csv'), cash_flows_sha256=file_sha(Path(ledger) / 'cash_flows.csv'))
    rec['hash'] = _digest(rec)
    Path(ledger).mkdir(parents=True, exist_ok=True)
    with open(Path(ledger) / 'journal.jsonl', 'a') as f:
        f.write(json.dumps(rec, sort_keys=True) + '\n')
    return rec


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'status'
    if cmd == 'halt':
        set_halt(' '.join(sys.argv[2:]) or 'halted by owner'); print('HALTED:', halted())
    elif cmd == 'resume':
        resume(); print('Kill switch cleared. The fund may trade at the next weekly run.')
    elif cmd == 'verify':
        print(f'journal OK: {verify()} records')
    else:
        print('HALTED: ' + halted() if halted() else 'not halted')
