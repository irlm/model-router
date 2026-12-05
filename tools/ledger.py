#!/usr/bin/env python3
"""Monthly usage ledger: what this machine actually ran, from the local Claude
Code transcripts (tools/usage_scan.py): subagent calls by type, tokens and
catalog-priced cost by model, and the last 30 days by model and effort.

The entry is this machine's own and stays on it: ~/.claude/model-router/ledger/usage-<date>.md
(CLAUDE_CONFIG_DIR moves it), beside the change log and the routed log. Nothing is
committed: the repository is public, and a usage entry can carry what a machine did.
Python so it runs on Linux, macOS and Windows; the widget runs it when the last entry is a month old.

Usage: python3 tools/ledger.py [--stdout]
"""
import argparse
import datetime
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / 'tools'))
import claude_home  # noqa: E402
import consumption  # noqa: E402
import savings  # noqa: E402
from status import claude_version, ledger_dir  # noqa: E402  (one copy of each; status.last_usage reads where this writes)


def body(today, claude, scan_text, usage, by_month=()):
    return (f"# Usage ledger, {today}\n\nClaude Code {claude or 'unknown'}. Catalog-equivalent prices (catalog/models.json); "
            "on a subscription they measure rate-limit headroom, not a bill.\n\n```\n" + scan_text + "```\n\n"
            "## Last 30 days by model and effort\n\n```\n" + consumption.text(usage) + "\n```\n"
            + (("\n## By month, against the first\n\n```\n" + "\n".join(by_month) + "\n```\n") if by_month else ''))


def run_scan():
    scan = subprocess.run([sys.executable, str(HERE / 'tools/usage_scan.py')], capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=HERE)
    if scan.returncode != 0:
        sys.exit(f'usage_scan failed:\n{scan.stderr}')
    return scan.stdout


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--stdout', action='store_true', help='print the entry instead of writing it')
    args = ap.parse_args(argv)
    today = datetime.date.today().isoformat()
    text = body(today, claude_version(), run_scan(), consumption.collect(30), savings.summary(savings.refresh(fresh=True))['lines'])
    if args.stdout:
        sys.stdout.write(text)
        return
    out = ledger_dir() / f'usage-{today}.md'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding='utf-8')
    print(f'wrote {out} (this machine only; nothing is committed)')


if __name__ == '__main__':
    main()
