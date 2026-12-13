-- Migration 004: Bo sung bang kenh ban hang dong (sales_channels) va cau hinh canh bao doanh thu (revenue_alert_configs)
-- Tuong thich Microsoft SQL Server (SSMS). Ban SQLite duoc khoi tao tu dong qua ensure_advanced_schema().

IF NOT EXISTS (SELECT 1 FROM sys.tables WHERE name = 'sales_channels')
BEGIN
    CREATE TABLE dbo.sales_channels (
        id INT IDENTITY(1,1) PRIMARY KEY,
        code NVARCHAR(50) NOT NULL UNIQUE,
        name NVARCHAR(120) NOT NULL UNIQUE,
        channel_type NVARCHAR(40) NOT NULL DEFAULT 'online', -- store | online | agency
        commission_rate DECIMAL(5,2) NOT NULL DEFAULT 0,
        is_active BIT NOT NULL DEFAULT 1,
        created_at DATETIME DEFAULT GETDATE()
    );
END;

IF NOT EXISTS (SELECT 1 FROM dbo.sales_channels WHERE code = 'store')
    INSERT INTO dbo.sales_channels (code, name, channel_type, commission_rate) VALUES ('store', N'Cửa hàng trực tiếp', 'store', 0);
IF NOT EXISTS (SELECT 1 FROM dbo.sales_channels WHERE code = 'shopee')
    INSERT INTO dbo.sales_channels (code, name, channel_type, commission_rate) VALUES ('shopee', N'Shopee', 'online', 6.5);
IF NOT EXISTS (SELECT 1 FROM dbo.sales_channels WHERE code = 'tiktok')
    INSERT INTO dbo.sales_channels (code, name, channel_type, commission_rate) VALUES ('tiktok', N'TikTok Shop', 'online', 7.0);
IF NOT EXISTS (SELECT 1 FROM dbo.sales_channels WHERE code = 'website')
    INSERT INTO dbo.sales_channels (code, name, channel_type, commission_rate) VALUES ('website', N'Website', 'online', 1.5);
IF NOT EXISTS (SELECT 1 FROM dbo.sales_channels WHERE code = 'agency')
    INSERT INTO dbo.sales_channels (code, name, channel_type, commission_rate) VALUES ('agency', N'Đại lý', 'agency', 12.0);

IF NOT EXISTS (SELECT 1 FROM sys.tables WHERE name = 'revenue_alert_configs')
BEGIN
    CREATE TABLE dbo.revenue_alert_configs (
        id INT IDENTITY(1,1) PRIMARY KEY,
        user_id INT NOT NULL DEFAULT 0,
        period_type NVARCHAR(20) NOT NULL DEFAULT 'month', -- month | quarter | year
        min_revenue_threshold DECIMAL(18,2) NOT NULL DEFAULT 0,
        low_stock_threshold INT NOT NULL DEFAULT 10,
        updated_at DATETIME DEFAULT GETDATE(),
        CONSTRAINT UQ_Alert_User_Period UNIQUE (user_id, period_type)
    );
END;
