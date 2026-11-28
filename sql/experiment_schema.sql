CREATE SCHEMA nir_experiment_01;

CREATE TABLE nir_experiment_01.customers (
    customer_id INTEGER GENERATED ALWAYS AS IDENTITY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(150) NOT NULL,

    CONSTRAINT pk_customers
        PRIMARY KEY (customer_id),

    CONSTRAINT uq_customers_email
        UNIQUE (email)
);

CREATE TABLE nir_experiment_01.orders (
    order_id INTEGER GENERATED ALWAYS AS IDENTITY,
    customer_id INTEGER NOT NULL,
    total_amount NUMERIC(10, 2) NOT NULL,

    CONSTRAINT pk_orders
        PRIMARY KEY (order_id),

    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES nir_experiment_01.customers(customer_id),

    CONSTRAINT chk_orders_amount
        CHECK (total_amount >= 0)
);

INSERT INTO nir_experiment_01.customers (name, email)
VALUES
    ('Анна', 'anna@example.com'),
    ('Мария', 'maria@example.com'),
    ('Иван', 'ivan@example.com');

INSERT INTO nir_experiment_01.orders
    (customer_id, total_amount)
VALUES
    (1, 1500),
    (1, 2500),
    (2, 1200),
    (2, 3500),
    (3, 2000),
    (3, 4500);

CREATE VIEW nir_experiment_01.customer_orders AS
SELECT
    c.customer_id,
    c.name,
    c.email,
    o.order_id,
    o.total_amount
FROM nir_experiment_01.customers AS c
JOIN nir_experiment_01.orders AS o
    ON c.customer_id = o.customer_id;

CREATE VIEW nir_experiment_01.customer_summary AS
SELECT
    customer_id,
    name,
    COUNT(order_id) AS order_count,
    SUM(total_amount) AS total_spent
FROM nir_experiment_01.customer_orders
GROUP BY customer_id, name;

CREATE INDEX idx_orders_customer
ON nir_experiment_01.orders(customer_id);