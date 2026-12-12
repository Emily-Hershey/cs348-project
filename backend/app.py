import sqlite3
from pathlib import Path

from flask import Flask, current_app, g, jsonify, request
from werkzeug.exceptions import HTTPException


def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(current_app.config['DATABASE'], timeout=10)
        g.db.row_factory = sqlite3.Row
        g.db.execute('PRAGMA foreign_keys = ON')
    return g.db


def integer(value, name, minimum=0):
    if isinstance(value, bool) or not str(value).isascii() or not str(value).isdigit():
        raise ValueError(f'{name} must be a whole number of at least {minimum}.')
    result = int(value)
    if not minimum <= result <= 2147483647:
        raise ValueError(f'{name} must be between {minimum} and 2147483647.')
    return result


def payload():
    data = request.get_json()
    if not isinstance(data, dict):
        raise ValueError('Send a JSON object.')
    return data


def cookie_values():
    data = payload()
    name = data.get('cookie_name')
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 100:
        raise ValueError('Cookie name must contain 1 to 100 characters.')
    quantity = integer(data.get('quantity'), 'Quantity')
    store_id = integer(data.get('store_id'), 'Store', 1)
    if not get_db().execute('SELECT 1 FROM Store WHERE store_id = ?', (store_id,)).fetchone():
        raise ValueError('Select an existing store.')
    return name.strip(), quantity, store_id


def create_app(database=None):
    app = Flask(__name__)
    app.config['DATABASE'] = str(database or Path(__file__).with_name('cookies.db'))

    @app.teardown_appcontext
    def close_db(error):
        db = g.pop('db', None)
        if db is not None:
            db.close()

    @app.errorhandler(ValueError)
    def invalid_input(error):
        return jsonify(error=str(error)), 400

    @app.errorhandler(sqlite3.IntegrityError)
    def integrity_error(error):
        return jsonify(error='Conflicting records: names must be unique within a store. Cookies with purchase history cannot be deleted.'), 409

    @app.errorhandler(sqlite3.OperationalError)
    def database_error(error):
        app.logger.exception('Database operation failed')
        return jsonify(error='Database unavailable or busy. Please retry.'), 503

    @app.errorhandler(HTTPException)
    def http_error(error):
        return jsonify(error=error.description), error.code

    @app.get('/api/stores')
    def stores():
        return jsonify([dict(r) for r in get_db().execute('SELECT * FROM Store ORDER BY address')])

    @app.get('/api/customers')
    def customers():
        store = request.args.get('store_id')
        db = get_db()
        if store is None:
            rows = db.execute('SELECT * FROM Customer ORDER BY customer_name')
        else:
            rows = db.execute(
                'SELECT * FROM Customer WHERE store_id = ? ORDER BY customer_name',
                (integer(store, 'Store', 1),),
            )
        return jsonify([dict(row) for row in rows])

    @app.get('/api/cookies')
    def cookies():
        return jsonify([dict(r) for r in get_db().execute('''
            SELECT c.*, s.address FROM Cookie c JOIN Store s USING (store_id)
            ORDER BY c.cookie_name, s.address
        ''')])

    @app.post('/api/cookies')
    def add_cookie():
        values = cookie_values()
        with get_db() as db:
            result = db.execute('INSERT INTO Cookie(cookie_name, quantity, store_id) VALUES (?, ?, ?)', values)
        return jsonify(cookie_id=result.lastrowid), 201

    @app.put('/api/cookies/<int:cookie_id>')
    def edit_cookie(cookie_id):
        values = cookie_values()
        with get_db() as db:
            db.execute('BEGIN IMMEDIATE')
            existing = db.execute('SELECT store_id FROM Cookie WHERE cookie_id = ?', (cookie_id,)).fetchone()
            if existing is None:
                return jsonify(error='Cookie not found.'), 404
            if existing['store_id'] != values[2] and db.execute('SELECT 1 FROM Purchase WHERE cookie_id = ?', (cookie_id,)).fetchone():
                return jsonify(error='A cookie with purchase history cannot move to another store.'), 409
            db.execute('UPDATE Cookie SET cookie_name = ?, quantity = ?, store_id = ? WHERE cookie_id = ?', (*values, cookie_id))
        return jsonify(message='Cookie updated.')

    @app.delete('/api/cookies/<int:cookie_id>')
    def delete_cookie(cookie_id):
        with get_db() as db:
            result = db.execute('DELETE FROM Cookie WHERE cookie_id = ?', (cookie_id,))
            if result.rowcount == 0:
                return jsonify(error='Cookie not found.'), 404
        return jsonify(message='Cookie deleted.')

    @app.get('/api/report')
    def report():
        clauses, params = [], []
        for field, expression, minimum in [
            ('store_id', 'c.store_id = ?', 1),
            ('min_quantity', 'c.quantity >= ?', 0),
            ('max_quantity', 'c.quantity <= ?', 0),
        ]:
            if request.args.get(field, '') != '':
                clauses.append(expression)
                params.append(integer(request.args[field], field, minimum))
        if request.args.get('min_quantity', '') and request.args.get('max_quantity', ''):
            if int(request.args['min_quantity']) > int(request.args['max_quantity']):
                raise ValueError('Minimum quantity cannot exceed maximum quantity.')
        where = ' WHERE ' + ' AND '.join(clauses) if clauses else ''
        rows = [dict(r) for r in get_db().execute('''
            SELECT c.cookie_id, c.cookie_name, c.quantity, s.address,
                   COALESCE(p.units_sold, 0) AS units_sold,
                   COALESCE(p.failed_attempts, 0) AS failed_attempts
            FROM Cookie c JOIN Store s USING (store_id)
            LEFT JOIN (
                SELECT cookie_id,
                       SUM(CASE WHEN successful = 1 THEN quantity ELSE 0 END) AS units_sold,
                       SUM(CASE WHEN successful = 0 THEN 1 ELSE 0 END) AS failed_attempts
                FROM Purchase GROUP BY cookie_id
            ) p ON p.cookie_id = c.cookie_id
        ''' + where + ' ORDER BY s.address, c.cookie_name', params)]
        total = sum(r['quantity'] for r in rows)
        return jsonify(rows=rows, summary={
            'cookie_count': len(rows), 'total_quantity': total,
            'average_quantity': round(total / len(rows), 2) if rows else 0,
            'units_sold': sum(r['units_sold'] for r in rows),
            'failed_attempts': sum(r['failed_attempts'] for r in rows),
        })

    @app.get('/api/purchases')
    def purchases():
        return jsonify([dict(r) for r in get_db().execute('''
            SELECT p.*, c.cookie_name, u.customer_name, s.address
            FROM Purchase p JOIN Cookie c USING (cookie_id)
            JOIN Customer u USING (customer_id) JOIN Store s ON s.store_id = c.store_id
            ORDER BY p.purchase_id DESC
        ''')])

    @app.post('/api/purchases')
    def purchase():
        data = payload()
        cookie_id = integer(data.get('cookie_id'), 'Cookie', 1)
        customer_id = integer(data.get('customer_id'), 'Customer', 1)
        quantity = integer(data.get('quantity'), 'Quantity', 1)
        with get_db() as db:
            db.execute('BEGIN IMMEDIATE')
            cookie = db.execute('SELECT * FROM Cookie WHERE cookie_id = ?', (cookie_id,)).fetchone()
            customer = db.execute('SELECT * FROM Customer WHERE customer_id = ?', (customer_id,)).fetchone()
            if cookie is None or customer is None:
                raise ValueError('Select an existing cookie and customer.')
            if cookie['store_id'] != customer['store_id']:
                raise ValueError('Customer and cookie must belong to the same store.')
            successful = cookie['quantity'] >= quantity
            if successful:
                db.execute('UPDATE Cookie SET quantity = quantity - ? WHERE cookie_id = ?', (quantity, cookie_id))
            result = db.execute('INSERT INTO Purchase(cookie_id, customer_id, quantity, successful) VALUES (?, ?, ?, ?)',
                                (cookie_id, customer_id, quantity, int(successful)))
        return jsonify(purchase_id=result.lastrowid, successful=successful,
                       message='Purchase completed.' if successful else 'Insufficient stock. Failed attempt recorded; stock unchanged.'), 201

    with app.app_context():
        db = get_db()
        db.executescript(Path(__file__).with_name('schema.sql').read_text())
        if db.execute('SELECT COUNT(*) FROM Store').fetchone()[0] == 0:
            db.executescript(Path(__file__).with_name('seed.sql').read_text())
    return app


if __name__ == '__main__':
    create_app().run(debug=True)
