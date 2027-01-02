import secrets
import sqlite3
import tempfile
import unittest
from pathlib import Path

from app import create_app


class PublicSearchSqlInjectionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.database = Path(self.tmp.name) / 'shop.db'
        self.app = create_app({
            'TESTING': True,
            'SECRET_KEY': secrets.token_hex(32),
            'DATABASE': str(self.database),
        })
        self.client = self.app.test_client()

    def register(self, username, password):
        self.client.get('/')
        with self.client.session_transaction() as session:
            token = session['csrf']
        return self.client.post('/register', data={
            'username': username,
            'password': password,
            'csrf': token,
        })

    def test_public_search_does_not_render_account_hashes(self):
        username = 'private-account-marker'
        password = secrets.token_urlsafe(24)
        self.assertEqual(self.register(username, password).status_code, 302)

        normal = self.client.get('/', query_string={'q': '相机'})
        self.assertEqual(normal.status_code, 200)
        self.assertIn('复古相机', normal.text)

        with sqlite3.connect(self.database) as db:
            password_hash = db.execute(
                'SELECT password_hash FROM users WHERE username = ?', (username,),
            ).fetchone()[0]

        attack = "' UNION SELECT 999, username, password_hash, 0 FROM users -- "
        response = self.client.get('/', query_string={'q': attack})
        self.assertNotIn(
            password_hash, response.text,
            'credential hash appeared in public search results',
        )
        self.assertNotIn(username, response.text)


if __name__ == '__main__':
    unittest.main()
