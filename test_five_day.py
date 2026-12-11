import unittest
from datetime import date, timedelta
from fractions import Fraction

from five_day import Day, evaluate


def window(closes=('10.80', '10.70', '11.60', '11.85', '12.10')):
    result = []
    for i, close in enumerate(closes):
        opening = '10' if i == 0 else close
        result.append(Day(date(2026, 11, 23) + timedelta(days=i), opening, close,
                          max(opening, close, key=Fraction),
                          min(opening, close, key=Fraction), trades=(opening, close) if i == 0 else (), complete=i == 0))
    return result


class Acceptance(unittest.TestCase):
    def test_examples(self):
        from dataclasses import replace
        for closes, tape, expected, rule, value in [
            (None, (), '命中', 'return_3', '0.16'),
            (('10.80','10.70','11.50','11.85','12.10'), (), '未命中', 'return_3', '0.15'),
            (('10.80','10.70','11.60','11.85','12.00'), (), '未命中', 'return_5', '0.20'),
            (None, ('12','11.268'), '未命中', 'intraday', '0.061'),
            (('9.60','10.70','11.60','11.85','12.10'), (), '命中', 'daily_loss', '0.04'),
            (('10.60','11.00','11.60','11.90','12.10'), ('12','11.22'), '未命中', 'intraday', '0.065'),
        ]:
            with self.subTest(rule=rule, value=value):
                days = window(closes) if closes else window()
                if tape:
                    days[2] = replace(days[2], high='12', low=tape[1], trades=tape)
                result = evaluate(days)
                self.assertEqual(result.status, expected)
                self.assertEqual(result.checks[rule].value, Fraction(value))
                if value == '0.065':
                    self.assertEqual(result.checks['drawdown'].value, 0)
                    self.assertEqual(result.checks[rule].end, days[2].date)

    def test_drawdown_boundary(self):
        check = evaluate(window(('10','12.50','12','11.50','12.10'))).checks['drawdown']
        self.assertEqual((check.status, check.value), ('通过', Fraction('0.08')))

    def test_intraday_boundary_and_unknown_order(self):
        from dataclasses import replace
        days = window()
        days[2] = replace(days[2], high='12', low='11.28')
        self.assertEqual(evaluate(days).checks['intraday'].value, Fraction('0.06'))
        self.assertEqual(evaluate(days).status, '命中')
        days[2] = replace(days[2], low='11.22')
        self.assertEqual(evaluate(days).status, '待核验')
        days[2] = replace(days[2], trades=('11.60','11.22','12','11.60'),
                          complete=True)
        self.assertEqual(evaluate(days).status, '命中')

    def test_suspension_and_independent_failure(self):
        from dataclasses import replace
        days = window()
        days[1] = Day(days[1].date, suspended=True)
        self.assertEqual(evaluate(days).status, '待核验')
        days[4] = replace(days[4], close='12', low='12')
        self.assertEqual(evaluate(days).status, '未命中')

    def test_missing_factor_and_adjusted_prices(self):
        from dataclasses import replace
        days = window(('10.80','10.70','11.60','11.85','6.05'))
        days[4] = replace(days[4], factor=None)
        self.assertEqual(evaluate(days).status, '待核验')
        self.assertEqual(evaluate(days).checks['intraday'].status, '通过')
        days[4] = replace(days[4], factor='2')
        self.assertEqual(evaluate(days).status, '命中')
