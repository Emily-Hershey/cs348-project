BEGIN IMMEDIATE;
INSERT INTO Store(store_id, address) VALUES
    (1, '101 Main Street'), (2, '250 University Avenue'), (3, '18 Market Square');
INSERT INTO Customer(customer_name, store_id) VALUES
    ('Alex Morgan', 1), ('Sam Rivera', 1), ('Jordan Lee', 2),
    ('Taylor Chen', 2), ('Casey Patel', 3), ('Riley Brooks', 3);
INSERT INTO Cookie(cookie_name, quantity, store_id) VALUES
    ('Chocolate Chip', 48, 1), ('Snickerdoodle', 24, 1), ('Double Chocolate', 12, 1),
    ('Chocolate Chip', 36, 2), ('Oatmeal Raisin', 18, 2), ('Lemon Sugar', 0, 2),
    ('Peanut Butter', 30, 3), ('Red Velvet', 15, 3), ('Shortbread', 60, 3);
COMMIT;
