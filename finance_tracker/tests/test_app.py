import unittest
from app import create_app, db, Transaction, User, money_cents


class FinanceTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({'TESTING': True, 'SQLALCHEMY_DATABASE_URI': 'sqlite://', 'WTF_CSRF_ENABLED': False, 'SECRET_KEY': 'test'})
        self.context = self.app.app_context()
        self.context.push()
        db.create_all()
        self.client = self.app.test_client()
        self.client.post('/register', data={'email': 'one@example.com', 'password': 'longpassword1'})
        self.client.post('/login', data={'email': 'one@example.com', 'password': 'longpassword1'})

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def add(self, **values):
        data = dict(kind='expense', amount='25.10', category='Food', occurred_on='2026-12-07', description='Lunch')
        data.update(values)
        return self.client.post('/transactions/new', data=data)

    def test_crud_and_exact_totals(self):
        self.add()
        self.add(kind='income', category='Salary', amount='100.20', description='Pay')
        page = self.client.get('/?month=2026-12').get_data(as_text=True)
        self.assertIn('75.10', page)
        row = db.session.scalar(db.select(Transaction).where(Transaction.kind == 'expense'))
        self.assertEqual(row.amount_cents, 2510)
        self.client.post(f'/transactions/{row.id}/edit', data=dict(kind='expense', amount='30.10', category='Bills', occurred_on='2026-12-07', description='Bill'))
        self.assertEqual(db.session.get(Transaction, row.id).amount_cents, 3010)
        self.client.post(f'/transactions/{row.id}/delete')
        self.assertEqual(db.session.query(Transaction).count(), 1)

    def test_users_cannot_read_modify_or_export_others(self):
        self.add(description='Private lunch')
        row_id = db.session.scalar(db.select(Transaction.id))
        self.client.post('/logout')
        self.client.post('/register', data={'email': 'two@example.com', 'password': 'longpassword2'})
        self.client.post('/login', data={'email': 'two@example.com', 'password': 'longpassword2'})
        self.assertNotIn('Private lunch', self.client.get('/').get_data(as_text=True))
        self.assertNotIn('Private lunch', self.client.get('/export.csv').get_data(as_text=True))
        self.assertEqual(self.client.get(f'/transactions/{row_id}/edit').status_code, 404)
        self.assertEqual(self.client.post(f'/transactions/{row_id}/delete').status_code, 404)

    def test_validation(self):
        for amount in ['-1', '0', 'NaN', 'Infinity', '1.001', '1000000000', 'bad']:
            self.add(amount=amount)
        self.add(occurred_on='2026-02-30')
        self.add(category='Invalid')
        self.assertEqual(db.session.query(Transaction).count(), 0)
        self.assertEqual(self.client.get('/?start=invalid').status_code, 400)
        self.assertEqual(self.client.get('/?month=2026-99').status_code, 400)

    def test_filters_sort_export_and_budget(self):
        self.add(amount='10.00', description='=SUM(A1)', occurred_on='2026-11-01')
        self.add(amount='20.00', description='Taxi', category='Travel')
        csv = self.client.get('/export.csv?category=Food').get_data(as_text=True)
        self.assertIn("'=SUM(A1)", csv)
        self.assertNotIn('Taxi', csv)
        page = self.client.get('/?start=2026-12-01&end=2026-12-31').get_data(as_text=True)
        self.assertIn('Taxi', page)
        self.assertNotIn('=SUM(A1)', page)
        self.client.post('/budget', data={'month': '2026-12', 'amount': '15.00'})
        self.assertIn('Over budget by', self.client.get('/?month=2026-12').get_data(as_text=True))
        rows = self.client.get('/export.csv?sort=amount_desc').get_data(as_text=True)
        self.assertLess(rows.index('Taxi'), rows.index('SUM'))

    def test_authentication_and_csrf(self):
        user = db.session.scalar(db.select(User))
        self.assertNotEqual(user.password_hash, 'longpassword1')
        self.client.post('/logout')
        self.assertEqual(self.client.get('/').status_code, 302)
        self.client.post('/login', data={'email': 'one@example.com', 'password': 'wrong'})
        self.assertEqual(self.client.get('/').status_code, 302)
        self.app.config['WTF_CSRF_ENABLED'] = True
        self.assertEqual(self.client.post('/login', data={}).status_code, 400)
        self.assertEqual(self.client.get('/login').status_code, 200)


if __name__ == '__main__':
    unittest.main()
