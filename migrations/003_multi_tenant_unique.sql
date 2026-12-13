-- Migration 003: Cho phep moi user tu do dat ma SKU va ma don hang rieng (Multi-Tenant UNIQUE)
-- Bo rang buoc UNIQUE toan bang tren products(sku) va orders(order_code),
-- thay bang UNIQUE theo cap (user_id, sku) va (user_id, order_code).

DECLARE @sql NVARCHAR(MAX) = N'';

SELECT @sql += N'ALTER TABLE dbo.products DROP CONSTRAINT ' + QUOTENAME(kc.name) + N';'
FROM sys.key_constraints kc
JOIN sys.tables t ON kc.parent_object_id = t.object_id
JOIN sys.index_columns ic ON kc.parent_object_id = ic.object_id AND kc.unique_index_id = ic.index_id
JOIN sys.columns c ON ic.object_id = c.object_id AND ic.column_id = c.column_id
WHERE kc.type = 'UQ' AND t.name = 'products' AND c.name = 'sku'
  AND kc.name <> 'UQ_Products_User_SKU';

SELECT @sql += N'ALTER TABLE dbo.orders DROP CONSTRAINT ' + QUOTENAME(kc.name) + N';'
FROM sys.key_constraints kc
JOIN sys.tables t ON kc.parent_object_id = t.object_id
JOIN sys.index_columns ic ON kc.parent_object_id = ic.object_id AND kc.unique_index_id = ic.index_id
JOIN sys.columns c ON ic.object_id = c.object_id AND ic.column_id = c.column_id
WHERE kc.type = 'UQ' AND t.name = 'orders' AND c.name = 'order_code'
  AND kc.name <> 'UQ_Orders_User_OrderCode';

IF LEN(@sql) > 0 EXEC sp_executesql @sql;

UPDATE dbo.products SET user_id = 1 WHERE user_id IS NULL;
UPDATE dbo.orders SET user_id = 1 WHERE user_id IS NULL;

IF NOT EXISTS (SELECT 1 FROM sys.key_constraints WHERE name = 'UQ_Products_User_SKU')
    ALTER TABLE dbo.products ADD CONSTRAINT UQ_Products_User_SKU UNIQUE (user_id, sku);

IF NOT EXISTS (SELECT 1 FROM sys.key_constraints WHERE name = 'UQ_Orders_User_OrderCode')
    ALTER TABLE dbo.orders ADD CONSTRAINT UQ_Orders_User_OrderCode UNIQUE (user_id, order_code);
