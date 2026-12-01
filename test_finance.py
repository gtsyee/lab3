"""Контрольные примеры для модели финансового калькулятора."""

import unittest
from decimal import Decimal, localcontext

from finance import InputError, deposit, loan, savings


class FinanceTests(unittest.TestCase):
    def test_deposit_with_monthly_capitalization(self):
        result = deposit('100 000', '12', '12')
        self.assertEqual(result.balance, Decimal('112682.50'))
        self.assertEqual(result.interest, Decimal('12682.50'))

    def test_annuity_loan_uses_unrounded_payment_for_total(self):
        result = loan('100000', '12', '12')
        self.assertEqual(result.payment, Decimal('8884.88'))
        self.assertEqual(result.total, Decimal('106618.55'))
        self.assertEqual(result.overpayment, Decimal('6618.55'))

    def test_savings_with_contributions_at_end_of_month(self):
        result = savings('10000', '5000', '12', '12')
        self.assertEqual(result.balance, Decimal('74680.77'))
        self.assertEqual(result.contributed, Decimal('70000.00'))
        self.assertEqual(result.interest, Decimal('4680.77'))

    def test_zero_rate(self):
        self.assertEqual(deposit('1000', '0', '3').interest, Decimal('0.00'))
        result = loan('1000', '0', '3')
        self.assertEqual(result.payment, Decimal('333.33'))
        self.assertEqual(result.total, Decimal('1000.00'))
        self.assertEqual(result.overpayment, Decimal('0.00'))
        self.assertEqual(
            savings('1000', '100', '0', '3').balance, Decimal('1300.00')
        )

    def test_money_parsing_and_half_up_rounding(self):
        for text in ('12 345,67', '12\u00a0345.67', '12\u202f345,67'):
            with self.subTest(text=text):
                result = deposit(text, '0', '1')
                self.assertEqual(result.balance, Decimal('12345.67'))
        self.assertEqual(deposit('0,50', '12', '1').balance, Decimal('0.51'))
        self.assertEqual(deposit('6', '1', '1').balance, Decimal('6.01'))
        self.assertEqual(loan('6', '1', '1').payment, Decimal('6.01'))
        self.assertEqual(savings('6', '1', '1', '1').balance, Decimal('7.01'))

    def test_models_with_one_month_or_no_top_up(self):
        self.assertEqual(loan('1000', '12', '1').total, Decimal('1010.00'))
        self.assertEqual(
            savings('0', '100', '12', '1').balance, Decimal('100.00')
        )
        self.assertEqual(
            savings('100', '0', '12', '12').balance,
            deposit('100', '12', '12').balance,
        )

    def test_allowed_limits(self):
        result = savings('1000000000', '1000000000', '100', '600')
        self.assertGreater(result.balance, result.contributed)
        with localcontext(prec=48):
            interest = result.balance - result.contributed
            self.assertEqual(interest, result.interest)
        tiny_rate = deposit('1', '0.0001', '600')
        self.assertEqual(tiny_rate.balance, Decimal('1.00'))
        self.assertEqual(loan('0,01', '0', '1').total, Decimal('0.01'))

    def test_invalid_amount_reports_principal_field(self):
        for value in ('', 'oops', '1e3', 'NaN', 'Infinity', '12 34',
                      '0', '-0,01', '1,001', '1000000001', '1' * 100):
            with self.subTest(value=value):
                with self.assertRaises(InputError) as caught:
                    deposit(value, '12', '12')
                self.assertEqual(caught.exception.field, 'principal')

    def test_invalid_rate_and_months_report_correct_field(self):
        inputs = [('-1', '3', 'rate'), ('100,01', '3', 'rate'),
                  ('1,00001', '3', 'rate'), ('0', '0', 'months'),
                  ('0', '601', 'months'), ('0', '1,5', 'months')]
        for rate, months, field in inputs:
            with self.subTest(rate=rate, months=months):
                with self.assertRaises(InputError) as caught:
                    loan('100', rate, months)
                self.assertEqual(caught.exception.field, field)

    def test_savings_rejects_all_zero_and_negative_contributions(self):
        for initial, contribution in (('0', '0'), ('1000', '-1')):
            with self.subTest(initial=initial, contribution=contribution):
                with self.assertRaises(InputError) as caught:
                    savings(initial, contribution, '12', '12')
                self.assertEqual(caught.exception.field, 'contribution')


if __name__ == '__main__':
    unittest.main()
