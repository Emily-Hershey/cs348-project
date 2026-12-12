import uuid
import unittest
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from app import create_app


class CookieAppTests(unittest.TestCase):
    def setUp(self):
        self.temp = Path(__file__).parent / ('test-' + uuid.uuid4().hex)
        self.temp.mkdir()
        self.database = self.temp / 'test.db'
        self.app = create_app(self.database)
        self.app.config['TESTING'] = True
        self.client = self.app.test_client()

    def tearDown(self):
        for file in self.temp.iterdir():
            file.unlink()
        self.temp.rmdir()

    def test_crud_and_report(self):
        filters = '?store_id=1&min_quantity=5&max_quantity=10'
        self.assertEqual(self.client.get('/api/report' + filters).json['rows'], [])
        cookie = {'cookie_name': 'Test Cookie', 'quantity': 8, 'store_id': 1}
        response = self.client.post('/api/cookies', json=cookie)
        self.assertEqual(response.status_code, 201)
        cookie_id = response.json['cookie_id']
        self.assertEqual(self.client.get('/api/report' + filters).json['summary']['total_quantity'], 8)
        cookie['quantity'] = 6
        self.assertEqual(self.client.put(f'/api/cookies/{cookie_id}', json=cookie).status_code, 200)
        self.assertEqual(self.client.get('/api/report' + filters).json['summary']['total_quantity'], 6)
        self.assertEqual(self.client.delete(f'/api/cookies/{cookie_id}').status_code, 200)
        self.assertEqual(self.client.get('/api/report' + filters).json['rows'], [])
        self.assertEqual(self.client.delete(f'/api/cookies/{cookie_id}').status_code, 404)

    def test_purchase_and_history_protection(self):
        order = {'cookie_id': 1, 'customer_id': 1, 'quantity': 5}
        self.assertTrue(self.client.post('/api/purchases', json=order).json['successful'])
        order['quantity'] = 100
        self.assertFalse(self.client.post('/api/purchases', json=order).json['successful'])
        self.assertEqual(next(c['quantity'] for c in self.client.get('/api/cookies').json if c['cookie_id'] == 1), 43)
        summary = self.client.get('/api/report?store_id=1').json['summary']
        self.assertEqual(summary['units_sold'], 5)
        self.assertEqual(summary['failed_attempts'], 1)
        self.assertEqual(len(self.client.get('/api/purchases').json), 2)
        self.assertEqual(self.client.delete('/api/cookies/1').status_code, 409)
        self.assertEqual(self.client.put('/api/cookies/1', json={
            'cookie_name': 'Chocolate Chip', 'quantity': 43, 'store_id': 2,
        }).status_code, 409)

    def test_validation_and_injection(self):
        for value in [-1, 1.5, True, None, 'abc', 2147483648]:
            self.assertEqual(self.client.post('/api/cookies', json={
                'cookie_name': 'Invalid', 'quantity': value, 'store_id': 1,
            }).status_code, 400)
        self.assertEqual(self.client.get('/api/report?min_quantity=20&max_quantity=10').status_code, 400)
        self.assertEqual(self.client.get('/api/report?store_id=1%20OR%201=1').status_code, 400)
        self.assertEqual(self.client.post('/api/purchases', json={
            'cookie_id': 1, 'customer_id': 3, 'quantity': 1,
        }).status_code, 400)
        self.assertEqual(self.client.post('/api/cookies', json={
            'cookie_name': 'Chocolate Chip', 'quantity': 1, 'store_id': 1,
        }).status_code, 409)
        self.assertEqual(self.client.post('/api/cookies', json={
            'cookie_name': "Cookie'); DROP TABLE Cookie; --", 'quantity': 1, 'store_id': 1,
        }).status_code, 201)
        self.assertEqual(len(self.client.get('/api/cookies').json), 10)

    def test_persistence_and_seed_once(self):
        self.client.delete('/api/cookies/1')
        restarted = create_app(self.database).test_client()
        self.assertEqual(len(restarted.get('/api/cookies').json), 8)
        self.assertEqual(len(restarted.get('/api/stores').json), 3)

    def test_store_customers(self):
        response = self.client.get('/api/customers?store_id=2')
        self.assertEqual(response.status_code, 200)
        self.assertEqual([customer['customer_name'] for customer in response.json],
                         ['Jordan Lee', 'Taylor Chen'])
        self.assertEqual(self.client.get('/api/customers?store_id=99').json, [])
        self.assertEqual(self.client.get('/api/customers?store_id=abc').status_code, 400)
        self.assertEqual(len(self.client.get('/api/customers').json), 6)

    def test_purchase_rolls_back_if_insert_fails(self):
        db = sqlite3.connect(self.database)
        try:
            db.execute("""
                CREATE TRIGGER reject_purchase BEFORE INSERT ON Purchase
                BEGIN
                    SELECT RAISE(ABORT, 'Purchase insert failed');
                END
            """)
        finally:
            db.close()
        response = self.client.post('/api/purchases', json={
            'cookie_id': 1, 'customer_id': 1, 'quantity': 5,
        })
        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.client.get('/api/purchases').json, [])
        inventory = self.client.get('/api/cookies').json
        self.assertEqual(next(cookie['quantity'] for cookie in inventory if cookie['cookie_id'] == 1), 48)

    def test_concurrent_purchases_cannot_oversell(self):
        def buy(_):
            with self.app.test_client() as client:
                response = client.post('/api/purchases', json={
                    'cookie_id': 1, 'customer_id': 1, 'quantity': 30,
                })
                self.assertEqual(response.status_code, 201)
                return response.json['successful']
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(buy, range(2))), [False, True])
        self.assertEqual(next(c['quantity'] for c in self.client.get('/api/cookies').json if c['cookie_id'] == 1), 18)


if __name__ == '__main__':
    unittest.main()

