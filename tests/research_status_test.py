#!/usr/bin/env python3
"""Regression tests for compiled research status (RQ) using the fictional demo dataset."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ENGINE_ROOT = Path(__file__).resolve().parents[1]
DEMO_DIR = ENGINE_ROOT / 'demo'


def main():
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        (out / 'api').mkdir()
        r = subprocess.run(
            [sys.executable, str(ENGINE_ROOT / 'explorer.py'), '--data', str(DEMO_DIR), '--out', str(out)],
            capture_output=True,
            text=True,
        )
        assert r.returncode == 0, f"explorer.py failed on demo: {r.stderr}"

        td = json.loads((out / 'api' / '_tree_data.json').read_text(encoding='utf-8'))
        N = td['N']
        RQ = td.get('RQ') or {}

        # 1. Privacy invariants: never emit RQ for living, under-13, or unverified-online-tree people
        for pid, entry in RQ.items():
            assert pid in N, f"RQ key {pid} not in N"
            assert not N[pid].get('lv'), f"Living person {pid} leaked into RQ"
            assert not N[pid].get('u13'), f"Under-13 person {pid} leaked into RQ"
            assert not N[pid].get('pub'), f"Unverified online tree person {pid} leaked into RQ"
            blob = json.dumps(entry, ensure_ascii=False).lower()
            assert 'private_archive' not in blob, f"private_archive leaked in RQ[{pid}]"
            assert '@' not in blob, f"email leaked in RQ[{pid}]"

        # 2. Exhausted ancestors in demo/research_ledger.json are compiled as Axis A
        for pid, min_cnt in [
            ('carmela_bellini', 3),
            ('pilar_ortega', 2),
            ('gennaro_rossi', 2),
            ('conrad_alder', 1),
        ]:
            r_ent = RQ.get(pid)
            assert r_ent and r_ent.get('st') == 'exh' and r_ent.get('ax') == 'a', f"Expected {pid} exh/a, got {r_ent}"
            assert r_ent.get('cnt', 0) >= min_cnt, f"Expected {pid} cnt >= {min_cnt}, got {r_ent}"

        # 3. Burial-only sweeps stay Axis B (do not mark missing parents as exhausted)
        lf = RQ.get('lorenzo_ferrari')
        assert lf and lf.get('ax') == 'b', f"Expected lorenzo_ferrari burial-only sweep to be ax=b, got {lf}"

        # 4. Unsearched missing-parent ancestors remain unmatched (Open)
        for open_pid in ('helene_vogt', 'bianca_conti', 'rosa_delgado'):
            assert open_pid not in RQ, f"Expected {open_pid} to stay open, got {RQ[open_pid]}"

        # 5. Unverified online tree nodes are present with pub=1 and excluded from RQ
        for pub_pid in ('DEMO-PUB1', 'DEMO-PUB2'):
            assert N.get(pub_pid, {}).get('pub') == 1, f"Expected {pub_pid} pub=1"
            assert pub_pid not in RQ, f"Unverified online tree node {pub_pid} should not be in RQ"

        print(f"research_status_test passed ({len(RQ)} demo RQ entries verified)")


if __name__ == '__main__':
    main()
