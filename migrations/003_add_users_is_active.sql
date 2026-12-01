USE RevenueSystemDB;
GO

IF OBJECT_ID('dbo.users', 'U') IS NOT NULL
   AND COL_LENGTH('dbo.users', 'is_active') IS NULL
BEGIN
    ALTER TABLE dbo.users
        ADD is_active INT NOT NULL
            CONSTRAINT DF_users_is_active DEFAULT (1) WITH VALUES;
END;
GO
