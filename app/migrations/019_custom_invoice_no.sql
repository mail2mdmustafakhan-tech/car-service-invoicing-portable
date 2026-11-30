-- Allow an invoice to be given a number by hand, instead of the next one
-- in the series.
--
-- This exists for one job: entering invoices that were raised on paper
-- before the application was in use, under the numbers they already
-- carry. Those numbers are on the customer's copy and in the books, and
-- re-numbering them would make the two disagree.
--
-- Off by default, and hidden until switched on. For everyday work the
-- numbering should not be somebody's decision: a series with gaps or
-- repeats in it is a series nobody can reconcile, and the surest way to
-- get one is to offer the box on every invoice. Switched on for the
-- afternoon the old files are entered, and switched off again.

ALTER TABLE settings
    ADD COLUMN allow_custom_invoice_no INTEGER NOT NULL DEFAULT 0;
