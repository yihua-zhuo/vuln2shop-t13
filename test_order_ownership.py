import tempfile
import unittest
from pathlib import Path

from app import create_app


class OrderOwnershipTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        config = {
            'TESTING': True,
            'SECRET_KEY': 'test-only',
            'DATABASE': str(Path(self.tmp.name) / 'shop.db'),
        }
        self.client = create_app(config).test_client()

    def post(self, url, data=None):
        self.client.get('/')
        with self.client.session_transaction() as session:
            token = session['csrf']
        return self.client.post(
            url, data={**(data or {}), 'csrf': token}, follow_redirects=True)

    def account(self, name):
        self.post('/register', {'username': name, 'password': 'password123'})
        return self.post('/login', {'username': name, 'password': 'password123'})

    def test_user_cannot_read_another_users_order(self):
        self.assertEqual(self.account('alice').status_code, 200)
        self.post('/cart', {'product_id': '1', 'quantity': '1'})
        self.post('/checkout')

        own_order = self.client.get('/orders/1')
        self.assertEqual(own_order.status_code, 200)
        self.assertIn('复古相机 × 1', own_order.text)
        self.assertIn('¥199.00', own_order.text)

        self.post('/logout')
        self.assertEqual(self.account('bob').status_code, 200)
        self.post('/cart', {'product_id': '3', 'quantity': '1'})
        self.post('/checkout')

        bob_order = self.client.get('/orders/2')
        self.assertEqual(bob_order.status_code, 200)
        self.assertIn('咖啡豆 500g × 1', bob_order.text)
        self.assertIn('¥24.50', bob_order.text)

        foreign_order = self.client.get('/orders/1')
        self.assertNotIn(
            '复古相机 × 1', foreign_order.text,
            'a user must not see another account\'s order items')


if __name__ == '__main__':
    unittest.main()
