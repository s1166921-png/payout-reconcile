import io
import json
import subprocess
import sys
import tempfile
from pathlib import Path
import unittest

import payout

class Reconciliation(unittest.TestCase):
    def assess(self, bank, **kwargs):
        s = 'settlement-id\tdeposit-date\ttotal-amount\tcurrency\tamount\nS1\t2026-11-10\t95,00\tEUR\t\nS1\t\t\t\t25,00\n'
        b = 'date,currency,amount,settlement_id\n' + bank
        return payout.check(io.StringIO(s), io.StringIO(b), native=True,
                            decimal_mark=',', **kwargs)[0]['status']

    def test_trusted_id_and_eu_amount(self):
        self.assertEqual(self.assess('2026-11-11,EUR,95.00,S1\n'), 'matched')

    def test_date_amount_only_candidate(self):
        self.assertEqual(self.assess('2026-11-11,EUR,95.00,\n'), 'review_candidate')

    def test_duplicate(self):
        self.assertEqual(self.assess('2026-11-11,EUR,95.00,S1\n'*2), 'duplicate_receipts')

    def test_wrong_currency(self):
        self.assertEqual(self.assess('2026-11-11,USD,95.00,S1\n'), 'currency_mismatch')

    def test_amount_mismatch(self):
        self.assertEqual(self.assess('2026-11-11,EUR,94.99,S1\n'), 'amount_mismatch')

    def test_two_leg_requires_provider_evidence(self):
        self.assertEqual(self.assess('2026-11-11,EUR,95.00,S1\n', indirect=True), 'missing_provider_evidence')

    def test_unknown_coverage(self):
        self.assertEqual(self.assess(''), 'coverage_unverified')

    def test_covered_no_record(self):
        self.assertEqual(self.assess('', coverage=(payout.day('2026-11-01'),payout.day('2026-11-20'))), 'not_found_in_statement')

    def test_shared_candidate(self):
        s = 'id,date,currency,amount\nS1,2026-11-10,EUR,95\nS2,2026-11-10,EUR,95\n'
        b = 'date,currency,amount,settlement_id\n2026-11-11,EUR,95,\n'
        self.assertEqual([r['status'] for r in payout.check(io.StringIO(s),io.StringIO(b))], ['ambiguous_candidate']*2)

    def run_native_tsv(self, *lines):
        header = 'settlement-id\tdeposit-date\ttotal-amount\tcurrency\tamount\n'
        bank = 'date,currency,amount,settlement_id\n2026-11-11,EUR,95,A\n2026-11-11,EUR,25,B\n'
        with tempfile.TemporaryDirectory() as tmp:
            tsv, csv_file = Path(tmp) / "input.tsv", Path(tmp) / "bank.csv"
            tsv.write_text(header + "\n".join(lines) + "\n", encoding="utf-8")
            csv_file.write_text(bank, encoding="utf-8")
            return subprocess.run([sys.executable, "payout.py", str(tsv), str(csv_file),
                                   "--amazon-v2", "--coverage", "2026-11-01", "2026-11-30"],
                                  capture_output=True, text=True)

    def test_cli_missing_summary_blocks_false_success_even_with_bank_credit(self):
        result = self.run_native_tsv("A\t2026-11-10\t95\tEUR\t", "B\t\t\t\t25", "B\t\t\t\t15")
        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertEqual(result.stdout, "")
        self.assertIn("line 3", result.stderr)
        self.assertIn("'B'", result.stderr)

    def test_cli_detail_before_summary_is_accepted_and_not_summed(self):
        result = self.run_native_tsv("B\t\t\t\t15", "A\t2026-11-10\t95\tEUR\t",
                                     "B\t2026-11-10\t25\tEUR\t", "A\t\t\t\t5")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([(r["id"], r["amount"], r["status"]) for r in json.loads(result.stdout)["settlements"]],
                         [("A", "95", "matched"), ("B", "25", "matched")])

    def test_cli_all_detail_rows_remain_no_summary_error(self):
        result = self.run_native_tsv("B\t\t\t\t15")
        self.assertEqual(result.returncode, 2)
        self.assertIn("no settlement summary rows", result.stderr)

    def test_cli_malformed_summary_remains_line_error(self):
        result = self.run_native_tsv("A\t2026-11-10\t95\tEUR\t", "B\t\t25\tEUR\t")
        self.assertEqual(result.returncode, 2)
        self.assertIn("line 3: unsupported date format", result.stderr)

    def test_cli_demo(self):
        p = subprocess.run([sys.executable,'payout.py','examples/amazon.tsv','examples/receipts.csv',
                            '--amazon-v2','--settlement-decimal',',','--coverage','2026-11-01','2026-11-30'],
                           capture_output=True,text=True)
        self.assertEqual(p.returncode, 1, p.stderr)
        self.assertEqual([r['status'] for r in json.loads(p.stdout)['settlements']],
                         ['matched','review_candidate','not_found_in_statement'])
