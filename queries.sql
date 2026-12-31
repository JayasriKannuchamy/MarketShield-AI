-- 1. COUNT counts rows. SUM counts positive labels because fraud is 0 or 1.
SELECT COUNT(*) AS purchases, SUM(fraud) AS fraud_cases FROM events;

-- 2. WHERE filters to alerts. SQL scores range from 0 to 1.
SELECT event, account, jpy, ROUND(score*100,2) AS risk
FROM events WHERE score >= 0.5 ORDER BY score DESC LIMIT 10;

-- 3. GROUP BY combines transactions from the same day.
SELECT DATE(time) AS day, COUNT(*) AS alerts, SUM(fraud) AS caught
FROM events WHERE score >= 0.5 GROUP BY DATE(time) ORDER BY day;

-- 4. A false positive is a benign event sent for review.
SELECT COUNT(*) AS false_alerts FROM events WHERE fraud=0 AND score>=0.5;

-- 5. Compare review volume and missed fraud at different thresholds.
WITH cuts(t) AS (VALUES(0.3),(0.5),(0.8))
SELECT t, SUM(score>=t) AS alerts, SUM(score<t AND fraud=1) AS missed
FROM events CROSS JOIN cuts GROUP BY t;
