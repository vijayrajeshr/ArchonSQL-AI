-- Deterministic Sample Seed Data for Archon SQL

INSERT INTO customers (customer_id, name, email, segment, region, created_at) VALUES
(1, 'Acme Corp', 'billing@acmecorp.com', 'Enterprise', 'North America', '2025-03-10 09:00:00'),
(2, 'Globex Systems', 'finance@globex.io', 'Enterprise', 'Europe', '2025-04-18 14:30:00'),
(3, 'Initech LLC', 'ops@initech.com', 'SMB', 'North America', '2025-06-05 11:15:00'),
(4, 'Soylent Retail', 'ap@soylentretail.co', 'SMB', 'Asia Pacific', '2025-07-22 08:45:00'),
(5, 'Umbrella Labs', 'procurement@umbrella.org', 'Enterprise', 'Europe', '2025-08-14 16:20:00'),
(6, 'Stark Home', 'tony@starkhome.net', 'Consumer', 'North America', '2025-09-01 10:05:00'),
(7, 'Wayne Gadgets', 'bruce@waynegadgets.com', 'Consumer', 'North America', '2025-10-12 13:40:00'),
(8, 'Hooli Ventures', 'accounts@hooli.vc', 'SMB', 'Asia Pacific', '2025-11-19 15:10:00'),
(9, 'Vehement Capital', 'team@vehement.cap', 'Enterprise', 'Europe', '2026-01-08 09:30:00'),
(10, 'Aria Lin', 'aria.lin@example.com', 'Consumer', 'Asia Pacific', '2026-02-14 17:00:00');

INSERT INTO products (product_id, sku, name, category, unit_price, is_active) VALUES
(1, 'EL-1001', 'ProBook 16 Laptop', 'Electronics', 1499.00, TRUE),
(2, 'EL-1002', 'NoiseCancel Studio Headphones', 'Electronics', 299.00, TRUE),
(3, 'EL-1003', '4K UltraWide Monitor', 'Electronics', 649.00, TRUE),
(4, 'HK-2001', 'Smart Espresso Machine', 'Home & Kitchen', 499.00, TRUE),
(5, 'HK-2002', 'AirPurify Pro HEPA', 'Home & Kitchen', 249.00, TRUE),
(6, 'OF-3001', 'Ergonomic Mesh Chair', 'Office', 399.00, TRUE),
(7, 'OF-3002', 'Standing Desk Dual Motor', 'Office', 599.00, TRUE),
(8, 'AC-4001', 'USB-C Thunderbolt Dock', 'Accessories', 189.00, TRUE),
(9, 'AC-4002', 'Mechanical Keyboard Tactile', 'Accessories', 149.00, TRUE),
(10, 'EL-1004', 'Legacy Tablet Gen 1', 'Electronics', 199.00, FALSE);

INSERT INTO orders (order_id, customer_id, order_date, status, total_amount, currency) VALUES
(101, 1, '2026-10-03 10:15:00', 'paid', 2848.10, 'USD'),
(102, 2, '2026-10-12 14:22:00', 'paid', 1947.00, 'USD'),
(103, 3, '2026-10-25 09:05:00', 'paid', 998.00, 'USD'),
(104, 4, '2026-11-02 11:45:00', 'paid', 1198.00, 'USD'),
(105, 5, '2026-11-11 16:30:00', 'paid', 2998.00, 'USD'),
(106, 6, '2026-11-18 12:00:00', 'refunded', 299.00, 'USD'),
(107, 7, '2026-11-24 18:10:00', 'paid', 838.00, 'USD'),
(108, 8, '2026-12-01 08:50:00', 'paid', 1497.00, 'USD'),
(109, 9, '2026-12-09 15:20:00', 'paid', 2596.00, 'USD'),
(110, 10, '2026-12-15 19:05:00', 'pending', 499.00, 'USD'),
(111, 1, '2026-08-19 10:00:00', 'paid', 1798.00, 'USD'),
(112, 2, '2026-09-05 13:15:00', 'cancelled', 649.00, 'USD');

INSERT INTO order_items (item_id, order_id, product_id, quantity, unit_price, discount_pct) VALUES
(1, 101, 1, 2, 1499.00, 5.00),
(2, 102, 3, 3, 649.00, 0.00),
(3, 103, 4, 2, 499.00, 0.00),
(4, 104, 7, 2, 599.00, 0.00),
(5, 105, 1, 2, 1499.00, 0.00),
(6, 106, 2, 1, 299.00, 0.00),
(7, 107, 3, 1, 649.00, 0.00),
(8, 107, 8, 1, 189.00, 0.00),
(9, 108, 4, 3, 499.00, 0.00),
(10, 109, 3, 4, 649.00, 0.00),
(11, 110, 4, 1, 499.00, 0.00),
(12, 111, 1, 1, 1499.00, 0.00),
(13, 111, 2, 1, 299.00, 0.00),
(14, 112, 3, 1, 649.00, 0.00);
