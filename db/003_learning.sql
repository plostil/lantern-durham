-- The site now also explains what the model learned from, stored beside the test results.
alter table test_results drop constraint test_results_test_check;
alter table test_results add constraint test_results_test_check check (test in ('recent', 'older', 'learning'));
