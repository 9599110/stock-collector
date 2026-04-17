-- ============================================
-- 诊断 stock_history_data 表的数据持久化问题
-- ============================================

-- 1. 检查表是否存在
SELECT 
    TABLE_NAME,
    TABLE_ROWS,
    DATA_LENGTH,
    INDEX_LENGTH,
    CREATE_TIME
FROM information_schema.TABLES
WHERE TABLE_SCHEMA = DATABASE()
AND TABLE_NAME = 'stock_history_data';

-- 2. 检查表是否有主键（修复后的SQL，使用表别名消除歧义）
SELECT 
    tc.CONSTRAINT_NAME,
    tc.CONSTRAINT_TYPE,
    kcu.COLUMN_NAME,
    kcu.ORDINAL_POSITION
FROM information_schema.table_constraints tc
JOIN information_schema.key_column_usage kcu
    ON tc.constraint_name = kcu.constraint_name
    AND tc.table_schema = kcu.table_schema
WHERE tc.table_schema = DATABASE()
AND tc.table_name = 'stock_history_data'
AND tc.constraint_type IN ('PRIMARY KEY', 'UNIQUE')
ORDER BY tc.constraint_type, kcu.ordinal_position;

-- 3. 检查表结构（查看完整的CREATE TABLE语句）
SHOW CREATE TABLE stock_history_data;

-- 4. 检查表的当前记录数
SELECT COUNT(*) as total_count FROM stock_history_data;

-- 5. 检查特定股票的数据（如果之前尝试插入过000005）
SELECT 
    code,
    date,
    COUNT(*) as count
FROM stock_history_data
WHERE code = '000005'
GROUP BY code, date
ORDER BY date DESC
LIMIT 10;

-- 6. 检查表的所有索引
SHOW INDEX FROM stock_history_data;

-- 7. 测试手动插入一条数据（验证表结构是否正确）
-- 注意：如果表有主键，重复插入会触发 ON DUPLICATE KEY UPDATE
INSERT INTO stock_history_data 
    (code, date, open, close, high, low, volume, amount, amplitude, change_pct, change_amount, turnover_rate)
VALUES 
    ('000005', '2024-01-01', 10.00, 10.50, 10.80, 9.90, 1000000, 10500000, 9.00, 5.00, 0.50, 1.50)
ON DUPLICATE KEY UPDATE
    open = VALUES(open),
    close = VALUES(close),
    high = VALUES(high),
    low = VALUES(low),
    volume = VALUES(volume),
    amount = VALUES(amount),
    amplitude = VALUES(amplitude),
    change_pct = VALUES(change_pct),
    change_amount = VALUES(change_amount),
    turnover_rate = VALUES(turnover_rate);

-- 8. 验证测试数据是否插入成功
SELECT * FROM stock_history_data 
WHERE code = '000005' AND date = '2024-01-01';

-- 9. 清理测试数据（可选）
-- DELETE FROM stock_history_data WHERE code = '000005' AND date = '2024-01-01';
