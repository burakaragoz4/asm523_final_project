IF DB_ID('test_db') IS NULL
    CREATE DATABASE test_db;
GO
USE test_db;
GO


IF OBJECT_ID('dbo.categories', 'U') IS NOT NULL DROP TABLE dbo.categories;
CREATE TABLE dbo.categories (
    id          INT IDENTITY(1,1) PRIMARY KEY,
    name        NVARCHAR(100) NOT NULL,
    description NVARCHAR(MAX),
    CONSTRAINT uq_category_name UNIQUE (name)
);
GO


IF OBJECT_ID('dbo.customers', 'U') IS NOT NULL DROP TABLE dbo.customers;
CREATE TABLE dbo.customers (
    id         INT IDENTITY(1,1) PRIMARY KEY,
    full_name  NVARCHAR(150) NOT NULL,
    email      NVARCHAR(200) NOT NULL,
    phone      NVARCHAR(30) NULL,
    created_at DATETIME2 DEFAULT SYSUTCDATETIME(),
    is_active  BIT NOT NULL DEFAULT 1,
    CONSTRAINT uq_customer_email UNIQUE (email)
);
GO


IF OBJECT_ID('dbo.products', 'U') IS NOT NULL DROP TABLE dbo.products;
CREATE TABLE dbo.products (
    id          INT IDENTITY(1,1) PRIMARY KEY,
    category_id INT NOT NULL,
    name        NVARCHAR(200) NOT NULL,
    price       DECIMAL(10,2) NOT NULL,
    stock       INT NOT NULL DEFAULT 0,
    status      NVARCHAR(20) NOT NULL DEFAULT 'active',
    created_at  DATETIME2 DEFAULT SYSUTCDATETIME(),
    CONSTRAINT fk_product_category FOREIGN KEY (category_id)
        REFERENCES dbo.categories(id),
    CONSTRAINT chk_price_positive CHECK (price >= 0),
    CONSTRAINT chk_stock_nonneg CHECK (stock >= 0)
);
GO
CREATE INDEX idx_product_name ON dbo.products(name);
CREATE INDEX idx_product_category ON dbo.products(category_id);
GO

-- Siparisler
IF OBJECT_ID('dbo.orders', 'U') IS NOT NULL DROP TABLE dbo.orders;
CREATE TABLE dbo.orders (
    id           INT IDENTITY(1,1) PRIMARY KEY,
    customer_id  INT NOT NULL,
    order_date   DATETIME2 DEFAULT SYSUTCDATETIME(),
    total_amount DECIMAL(12,2) NOT NULL DEFAULT 0,
    status       NVARCHAR(20) NOT NULL DEFAULT 'pending',
    CONSTRAINT fk_order_customer FOREIGN KEY (customer_id)
        REFERENCES dbo.customers(id) ON DELETE CASCADE
);
GO
CREATE INDEX idx_order_customer ON dbo.orders(customer_id);
CREATE INDEX idx_order_date ON dbo.orders(order_date);
GO


IF OBJECT_ID('dbo.order_items', 'U') IS NOT NULL DROP TABLE dbo.order_items;
CREATE TABLE dbo.order_items (
    order_id   INT NOT NULL,
    product_id INT NOT NULL,
    quantity   INT NOT NULL DEFAULT 1,
    unit_price DECIMAL(10,2) NOT NULL,
    CONSTRAINT pk_order_items PRIMARY KEY (order_id, product_id),
    CONSTRAINT fk_item_order FOREIGN KEY (order_id)
        REFERENCES dbo.orders(id),
    CONSTRAINT fk_item_product FOREIGN KEY (product_id)
        REFERENCES dbo.products(id),
    CONSTRAINT chk_quantity_positive CHECK (quantity > 0)
);
GO


IF OBJECT_ID('dbo.audit_log', 'U') IS NOT NULL DROP TABLE dbo.audit_log;
CREATE TABLE dbo.audit_log (
    action     NVARCHAR(50) NOT NULL,
    table_name NVARCHAR(50) NOT NULL,
    logged_at  DATETIME2 DEFAULT SYSUTCDATETIME(),
    detail     NVARCHAR(255)
);
GO


IF OBJECT_ID('dbo.trg_order_item_after_insert', 'TR') IS NOT NULL
    DROP TRIGGER dbo.trg_order_item_after_insert;
GO
CREATE TRIGGER dbo.trg_order_item_after_insert
ON dbo.order_items
AFTER INSERT
AS
BEGIN
    SET NOCOUNT ON;
    UPDATE p SET p.stock = p.stock - i.quantity
    FROM dbo.products p
    JOIN inserted i ON p.id = i.product_id;

    INSERT INTO dbo.audit_log(action, table_name, detail)
    SELECT 'INSERT', 'order_items',
           CONCAT('product=', i.product_id, ' qty=', i.quantity)
    FROM inserted i;
END;
GO


IF OBJECT_ID('dbo.recalc_order_total', 'P') IS NOT NULL
    DROP PROCEDURE dbo.recalc_order_total;
GO
CREATE PROCEDURE dbo.recalc_order_total @order_id INT
AS
BEGIN
    SET NOCOUNT ON;
    UPDATE o SET o.total_amount = ISNULL((
        SELECT SUM(quantity * unit_price)
        FROM dbo.order_items WHERE order_id = @order_id), 0)
    FROM dbo.orders o WHERE o.id = @order_id;
END;
GO


IF OBJECT_ID('dbo.customer_order_count', 'FN') IS NOT NULL
    DROP FUNCTION dbo.customer_order_count;
GO
CREATE FUNCTION dbo.customer_order_count(@customer_id INT)
RETURNS INT
AS
BEGIN
    DECLARE @cnt INT;
    SELECT @cnt = COUNT(*) FROM dbo.orders WHERE customer_id = @customer_id;
    RETURN @cnt;
END;
GO


INSERT INTO dbo.categories (name, description) VALUES
    (N'Elektronik', N'Elektronik urunler'),
    (N'Kitap', N'Basili ve dijital kitaplar'),
    (N'Giyim', N'Giyim ve aksesuar');

INSERT INTO dbo.customers (full_name, email, phone) VALUES
    (N'Ahmet Yilmaz', N'ahmet@example.com', N'0500 000 0001'),
    (N'Ayse Demir', N'ayse@example.com', N'0500 000 0002'),
    (N'Mehmet Kaya', N'mehmet@example.com', NULL);

INSERT INTO dbo.products (category_id, name, price, stock, status) VALUES
    (1, N'Kablosuz Kulaklik', 799.90, 50, 'active'),
    (1, N'Mekanik Klavye', 1299.00, 30, 'active'),
    (2, N'Veritabani Sistemleri', 250.00, 100, 'active'),
    (3, N'Pamuklu Tisort', 149.99, 200, 'active');

INSERT INTO dbo.orders (customer_id, status) VALUES (1, 'paid'), (2, 'pending');

INSERT INTO dbo.order_items (order_id, product_id, quantity, unit_price) VALUES
    (1, 1, 2, 799.90),
    (1, 3, 1, 250.00),
    (2, 4, 3, 149.99);

EXEC dbo.recalc_order_total 1;
EXEC dbo.recalc_order_total 2;
GO
