# Changelog

All notable changes to this project are documented in this file.
The format follows Keep a Changelog and versions follow Semantic Versioning.

## [1.0.0] - 2026-12-09

### Added

- Expense model with Decimal money handling and nine expense categories.
- CSV importer accepting English and Chinese headers, with per-row issue
  collection instead of aborting the whole import.
- Rule-based categorisation for dining, transport, lodging, office,
  communication, medical, education and entertainment spending.
- Monthly budget execution tracking per category, including over-budget
  flags and execution rates.
- Anomaly detection for duplicate entries, single-transaction over-limit
  spending and large reimbursable expenses without a receipt.
- Monthly reports and per-payer reimbursement claim generation with
  plain-text formatting for terminals and email.
- Runnable demo under `examples/demo.py` and a unittest suite that
  includes seeded randomised tests checked against brute-force reference
  implementations.
