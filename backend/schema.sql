CREATE TABLE IF NOT EXISTS Store (
    store_id INTEGER PRIMARY KEY,
    address TEXT NOT NULL CHECK(length(trim(address)) > 0)
);
CREATE TABLE IF NOT EXISTS Customer (
    customer_id INTEGER PRIMARY KEY,
    customer_name TEXT NOT NULL CHECK(length(trim(customer_name)) > 0),
    store_id INTEGER NOT NULL REFERENCES Store(store_id) ON DELETE RESTRICT
);
CREATE TABLE IF NOT EXISTS Cookie (
    cookie_id INTEGER PRIMARY KEY,
    cookie_name TEXT NOT NULL COLLATE NOCASE CHECK(length(trim(cookie_name)) BETWEEN 1 AND 100),
    quantity INTEGER NOT NULL CHECK(typeof(quantity) = 'integer' AND quantity >= 0),
    store_id INTEGER NOT NULL REFERENCES Store(store_id) ON DELETE RESTRICT,
    UNIQUE(store_id, cookie_name)
);
CREATE TABLE IF NOT EXISTS Purchase (
    purchase_id INTEGER PRIMARY KEY,
    cookie_id INTEGER NOT NULL REFERENCES Cookie(cookie_id) ON DELETE RESTRICT,
    customer_id INTEGER NOT NULL REFERENCES Customer(customer_id) ON DELETE RESTRICT,
    quantity INTEGER NOT NULL CHECK(typeof(quantity) = 'integer' AND quantity > 0),
    successful INTEGER NOT NULL CHECK(successful IN (0, 1))
);
CREATE INDEX IF NOT EXISTS idx_cookie_store_quantity ON Cookie(store_id, quantity);
CREATE INDEX IF NOT EXISTS idx_cookie_quantity ON Cookie(quantity);
CREATE INDEX IF NOT EXISTS idx_purchase_cookie ON Purchase(cookie_id);
CREATE INDEX IF NOT EXISTS idx_purchase_customer ON Purchase(customer_id);
CREATE INDEX IF NOT EXISTS idx_customer_store ON Customer(store_id);
