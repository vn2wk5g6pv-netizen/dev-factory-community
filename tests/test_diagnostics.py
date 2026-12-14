import unittest

from dfcommunity.diagnostics import check_summary


class DiagnosticsTest(unittest.TestCase):
    def test_unittest_failure_names_and_exception_types_only(self):
        output = '''stdout: AUTH_TOKEN=private-stdout-value
======================================================================
FAIL: test_negative (tests.test_padding.PaddingTest.test_negative)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/private/customer/test_padding.py", line 18, in test_negative
    self.assertEqual(value, "private-expected-value")
AssertionError: 'private-actual-value' != 'private-expected-value'
======================================================================
ERROR: test_request (tests.test_api.ApiTest.test_request)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/private/customer/test_api.py", line 9, in test_request
    raise ValueError("private-exception-message")
ValueError: private-exception-message
'''
        self.assertEqual(check_summary(output).splitlines(), [
            'Test: tests.test_padding.PaddingTest.test_negative',
            'Exception: AssertionError',
            'Test: tests.test_api.ApiTest.test_request',
            'Exception: ValueError',
        ])

    def test_pytest_summary_and_assertion_output(self):
        output = '''E       AssertionError: private-assertion-message
E       assert 'private-value' == 'another-private-value'
--------------------------- Captured stdout call ---------------------------
secret=private-stdout
=========================== short test summary info ===========================
FAILED tests/test_padding.py::test_negative - AssertionError: private-value
FAILED tests/test_http.py::TestClient::test_get - requests.exceptions.HTTPError: private-url
ERROR tests/test_import.py - ImportError: private-module-details
'''
        self.assertEqual(check_summary(output).splitlines(), [
            'Exception: AssertionError',
            'Test: tests/test_padding.py::test_negative',
            'Test: tests/test_http.py::TestClient::test_get',
            'Exception: requests.exceptions.HTTPError',
            'Test: tests/test_import.py',
            'Exception: ImportError',
        ])

    def test_unittest_old_and_new_identifiers_are_deduplicated(self):
        output = '''FAIL: test_negative (test_padding.PaddingTest)
FAIL: test_negative (test_padding.PaddingTest.test_negative)
AssertionError: first private message
AssertionError: second private message
'''
        self.assertEqual(check_summary(output).splitlines(), [
            'Test: test_padding.PaddingTest.test_negative',
            'Exception: AssertionError',
        ])

    def test_parameterized_and_unsafe_nodeids_are_not_copied(self):
        output = '''FAILED tests/test_auth.py::test_login[private-password] - ValueError: private-value
FAIL: test_login (test_auth.AuthTest.test_login) (password='private-password')
FAILED /private/customer/test_auth.py::test_login - ValueError: private-value
FAILED ../private/test_auth.py::test_login - ValueError: private-value
FAILED https://private.example/test_auth.py::test_login - ValueError: private-value
FAILED C:\\private\\test_auth.py::test_login - ValueError: private-value
FAILED tests/test_auth.py::test_login - assert 'private-password' == 'another-private-password'
'''
        self.assertEqual(check_summary(output), 'Test: tests/test_auth.py::test_login')

    def test_limits_unique_records_in_order(self):
        output = '\n'.join(
            f'FAILED tests/test_many.py::test_case_{number}'
            for number in list(range(20)) + list(range(20))
        )
        self.assertEqual(check_summary(output).splitlines(), [
            f'Test: tests/test_many.py::test_case_{number}' for number in range(10)
        ])

    def test_output_is_bounded_without_truncating_identifiers(self):
        oversized = 'tests/test_many.py::test_' + 'x' * 3000
        output = 'FAILED ' + oversized + '\n' + '\n'.join(
            f'FAILED tests/test_many.py::test_{number}_' + 'x' * 300
            for number in range(12)
        )
        summary = check_summary(output)
        self.assertLessEqual(len(summary.encode('utf-8')), 2048)
        self.assertLessEqual(len(summary.splitlines()), 10)
        self.assertNotIn(oversized, summary)
        self.assertTrue(summary.startswith('Test: tests/test_many.py::test_0_'))
        self.assertTrue(all(line.endswith('x' * 300) for line in summary.splitlines()))

    def test_unknown_output_has_no_log_contents(self):
        for output in ('', 'private-stdout-value',
                       'PASSED tests/test_auth.py::test_login\nsecret=private-value',
                       'E       authorization_token: private-value'):
            with self.subTest(output=output):
                self.assertEqual(check_summary(output),
                                 'No recognized failing test identifiers or exception types.')

    def test_exception_names_without_messages(self):
        output = '''E   Failed: private-pytest-fail-message
custom.DomainError: private-domain-message
KeyboardInterrupt
raise ValueError("private-source-line")
'''
        self.assertEqual(check_summary(output).splitlines(), [
            'Exception: Failed',
            'Exception: custom.DomainError',
            'Exception: KeyboardInterrupt',
        ])
