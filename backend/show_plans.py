from pathlib import Path
from uuid import uuid4

from app import create_app, get_db


def show_plan(db, label, sql):
    print(f'\n{label}')
    for row in db.execute('EXPLAIN QUERY PLAN ' + sql):
        print(row['detail'])


def show_request_plan(db, client, label, path):
    queries = []
    db.set_trace_callback(queries.append)
    try:
        response = client.get(path)
        if response.status_code != 200:
            raise RuntimeError(response.get_json())
    finally:
        db.set_trace_callback(None)
    for query in queries:
        show_plan(db, label, query)


def main():
    database = Path(__file__).with_name(f'demo-{uuid4().hex}.db')
    try:
        app = create_app(database)
        client = app.test_client()
        with app.app_context():
            db = get_db()
            show_request_plan(db, client, 'Report by stock across all stores (seed data)',
                              '/api/report?min_quantity=12&max_quantity=24')
            show_request_plan(db, client, 'Purchase customer dropdown', '/api/customers?store_id=1')
            with db:
                db.executemany(
                    'INSERT INTO Cookie(cookie_name, quantity, store_id) VALUES (?, ?, ?)',
                    [(f'Demo cookie {stock}', stock, store)
                     for store in range(1, 4) for stock in range(1000)],
                )
                db.execute('ANALYZE')
            show_request_plan(db, client, 'Report by store and stock (3,000 added demo cookies)',
                              '/api/report?store_id=1&min_quantity=12&max_quantity=24')
            show_plan(db, 'Cookie deletion checks purchase history',
                      'DELETE FROM Cookie WHERE cookie_id = 1')
            show_plan(db, 'Customer deletion checks purchase history',
                      'DELETE FROM Customer WHERE customer_id = 1')
            print('\nCookie indexes (unique: 1 = yes)')
            for index in db.execute("PRAGMA index_list('Cookie')"):
                print(index['name'], index['unique'])
    finally:
        database.unlink(missing_ok=True)


if __name__ == '__main__':
    main()
