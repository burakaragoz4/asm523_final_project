CREATE TABLE categories (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    name        VARCHAR(100) NOT NULL,
    description TEXT,
    UNIQUE KEY uq_category_name (name)
) ENGINE=InnoDB COMMENT='Urun kategorileri';


CREATE TABLE customers (
    id           INT AUTO_INCREMENT PRIMARY KEY,
    full_name    VARCHAR(150) NOT NULL,
    email        VARCHAR(200) NOT NULL,
    phone        VARCHAR(30),
    created_at   DATETIME DEFAULT CURRENT_TIMESTAMP,
    is_active    TINYINT(1) NOT NULL DEFAULT 1,
    UNIQUE KEY uq_customer_email (email)
) ENGINE=InnoDB COMMENT='Musteri kayitlari';


CREATE TABLE products (
    id           INT AUTO_INCREMENT PRIMARY KEY,
    category_id  INT NOT NULL,
    name         VARCHAR(200) NOT NULL,
    price        DECIMAL(10,2) NOT NULL,
    stock        INT NOT NULL DEFAULT 0,
    status       ENUM('active','passive','discontinued') NOT NULL DEFAULT 'active',
    created_at   DATETIME DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_product_category FOREIGN KEY (category_id)
        REFERENCES categories(id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT chk_price_positive CHECK (price >= 0),
    CONSTRAINT chk_stock_nonneg CHECK (stock >= 0),
    INDEX idx_product_name (name),
    INDEX idx_product_category (category_id)
) ENGINE=InnoDB COMMENT='Urun katalogu';


CREATE TABLE orders (
    id           INT AUTO_INCREMENT PRIMARY KEY,
    customer_id  INT NOT NULL,
    order_date   DATETIME DEFAULT CURRENT_TIMESTAMP,
    total_amount DECIMAL(12,2) NOT NULL DEFAULT 0,
    status       VARCHAR(20) NOT NULL DEFAULT 'pending',
    CONSTRAINT fk_order_customer FOREIGN KEY (customer_id)
        REFERENCES customers(id) ON DELETE CASCADE,
    INDEX idx_order_customer (customer_id),
    INDEX idx_order_date (order_date)
) ENGINE=InnoDB COMMENT='Musteri siparisleri';


CREATE TABLE order_items (
    order_id     INT NOT NULL,
    product_id   INT NOT NULL,
    quantity     INT NOT NULL DEFAULT 1,
    unit_price   DECIMAL(10,2) NOT NULL,
    PRIMARY KEY (order_id, product_id),               
    CONSTRAINT fk_item_order FOREIGN KEY (order_id)
        REFERENCES orders(id) ON DELETE CASCADE,
    CONSTRAINT fk_item_product FOREIGN KEY (product_id)
        REFERENCES products(id) ON DELETE RESTRICT,
    CONSTRAINT chk_quantity_positive CHECK (quantity > 0)
) ENGINE=InnoDB COMMENT='Siparis satir kalemleri';


CREATE TABLE audit_log (
    action     VARCHAR(50) NOT NULL,
    table_name VARCHAR(50) NOT NULL,
    logged_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
    detail     VARCHAR(255)
) ENGINE=InnoDB COMMENT='PK olmayan denetim tablosu';


DELIMITER //
CREATE TRIGGER trg_order_item_after_insert
AFTER INSERT ON order_items
FOR EACH ROW
BEGIN
    UPDATE products SET stock = stock - NEW.quantity WHERE id = NEW.product_id;
    INSERT INTO audit_log(action, table_name, detail)
    VALUES ('INSERT', 'order_items',
            CONCAT('product=', NEW.product_id, ' qty=', NEW.quantity));
END//
DELIMITER ;


DELIMITER //
CREATE PROCEDURE recalc_order_total(IN p_order_id INT)
BEGIN
    UPDATE orders o
    SET o.total_amount = (
        SELECT COALESCE(SUM(quantity * unit_price), 0)
        FROM order_items WHERE order_id = p_order_id
    )
    WHERE o.id = p_order_id;
END//
DELIMITER ;


DELIMITER //
CREATE FUNCTION customer_order_count(p_customer_id INT)
RETURNS INT
DETERMINISTIC
READS SQL DATA
BEGIN
    DECLARE cnt INT;
    SELECT COUNT(*) INTO cnt FROM orders WHERE customer_id = p_customer_id;
    RETURN cnt;
END//
DELIMITER ;


INSERT INTO categories (name, description) VALUES
    ('Elektronik', 'Elektronik urunler'),
    ('Kitap', 'Basili ve dijital kitaplar'),
    ('Giyim', 'Giyim ve aksesuar');

INSERT INTO customers (full_name, email, phone) VALUES
    ('Ahmet Yilmaz', 'ahmet@example.com', '0500 000 0001'),
    ('Ayse Demir', 'ayse@example.com', '0500 000 0002'),
    ('Mehmet Kaya', 'mehmet@example.com', NULL);

INSERT INTO products (category_id, name, price, stock, status) VALUES
    (1, 'Kablosuz Kulaklik', 799.90, 50, 'active'),
    (1, 'Mekanik Klavye', 1299.00, 30, 'active'),
    (2, 'Veritabani Sistemleri', 250.00, 100, 'active'),
    (3, 'Pamuklu Tisort', 149.99, 200, 'active');

INSERT INTO orders (customer_id, status) VALUES (1, 'paid'), (2, 'pending');

INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES
    (1, 1, 2, 799.90),
    (1, 3, 1, 250.00),
    (2, 4, 3, 149.99);

CALL recalc_order_total(1);
CALL recalc_order_total(2);
