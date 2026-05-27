-- ══════════════════════════════════════════════════════════════════════
--  FGF SENTINEL — QUERY CHEAT SHEET
--  All queries your backend and agent need, ready to copy-paste.
--  Bind parameters use SQLite :name syntax (or ? positional).
--  Run all at once: sqlite3 data/sentinel.db < data/queries.sql
-- ══════════════════════════════════════════════════════════════════════


-- ── AGENT TOOLS ─────────────────────────────────────────────────────────────

-- 1. Get live defect rate for a batch and compare against customer SLA
--    → Agent calls this after every qc_result insert
SELECT
    b.batch_id,
    b.line_id,
    p.name                                          AS product,
    c.name                                          AS customer,
    b.produced_qty,
    b.defect_qty,
    ROUND(100.0 * b.defect_qty / b.produced_qty, 2) AS defect_pct,
    ROUND(cs.max_defect_pct * 100, 2)               AS sla_threshold_pct,
    cs.repack_approved,
    cs.b_grade_approved,
    CASE WHEN (1.0 * b.defect_qty / b.produced_qty) >= cs.max_defect_pct
         THEN 1 ELSE 0 END                          AS sla_breached
FROM batches b
JOIN products p        ON b.sku_id      = p.sku_id
JOIN customers c       ON b.customer_id = c.customer_id
JOIN customer_specs cs ON cs.customer_id = b.customer_id
                       AND cs.sku_id     = b.sku_id
WHERE b.batch_id = :batch_id;     -- bind parameter


-- 2. Look up what a specific customer will accept for a SKU
--    → Agent calls this when deciding recovery action
SELECT
    cs.max_defect_pct,
    cs.repack_approved,
    cs.b_grade_approved,
    c.name  AS customer_name,
    p.name  AS product_name
FROM customer_specs cs
JOIN customers c ON cs.customer_id = c.customer_id
JOIN products  p ON cs.sku_id      = p.sku_id
WHERE cs.customer_id = :customer_id
  AND cs.sku_id      = :sku_id;


-- 3. Count recent defect events by type for a batch (last N minutes)
--    → Agent uses this to detect escalating patterns
SELECT
    defect_type,
    severity,
    COUNT(*)                        AS event_count,
    ROUND(AVG(confidence_score),2)  AS avg_confidence
FROM qc_results
WHERE batch_id  = :batch_id
  AND timestamp >= datetime('now', :window)   -- e.g. '-30 minutes'
GROUP BY defect_type, severity
ORDER BY event_count DESC;


-- 4. Check for food_safety events in the last hour across all lines
--    → Agent polls this every few minutes as a safety sweep
SELECT
    q.batch_id,
    b.line_id,
    q.defect_type,
    q.confidence_score,
    q.timestamp
FROM qc_results q
JOIN batches b ON q.batch_id = b.batch_id
WHERE q.severity  = 'food_safety'
  AND q.timestamp >= datetime('now', '-60 minutes')
ORDER BY q.timestamp DESC;


-- 5. Get all in-progress batches at a glance (dashboard feed)
SELECT
    b.batch_id,
    b.line_id,
    p.name                                           AS product,
    c.name                                           AS customer,
    b.target_qty,
    b.produced_qty,
    b.defect_qty,
    ROUND(100.0 * b.defect_qty / NULLIF(b.produced_qty,0), 1) AS defect_pct,
    ROUND(cs.max_defect_pct * 100, 1)                AS sla_threshold_pct,
    b.status,
    b.expected_completion
FROM batches b
JOIN products p        ON b.sku_id      = p.sku_id
JOIN customers c       ON b.customer_id = c.customer_id
JOIN customer_specs cs ON cs.customer_id = b.customer_id
                       AND cs.sku_id     = b.sku_id
WHERE b.status = 'in_progress'
ORDER BY defect_pct DESC;


-- 6. Log a new agent decision
INSERT INTO decision_log (batch_id, recommended_action, reasoning, status, created_at)
VALUES (:batch_id, :action, :reasoning, 'pending', datetime('now'));


-- 7. Mark a decision as accepted or overridden
UPDATE decision_log
SET    status = :new_status   -- 'accepted' | 'overridden' | 'expired'
WHERE  decision_id = :decision_id;


-- 7b. Update batch status
UPDATE batches
SET    status = :new_status   -- 'at_risk' | 'in_recovery' | 'completed' | 'failed'
WHERE  batch_id = :batch_id;


-- 8. Log a new defect event and update the batch counter in one transaction
-- (run both statements together)
INSERT INTO qc_results (batch_id, sku_id, timestamp, defect_type, severity, confidence_score)
VALUES (:batch_id, :sku_id, datetime('now'), :defect_type, :severity, :confidence);

UPDATE batches
SET    defect_qty   = defect_qty + 1,
       produced_qty = produced_qty + 1
WHERE  batch_id = :batch_id;


-- ── BACKEND / DASHBOARD ──────────────────────────────────────────────────────

-- 9. Defect breakdown for a completed batch (for the post-shift report)
SELECT
    defect_type,
    severity,
    COUNT(*)                       AS total,
    ROUND(AVG(confidence_score),2) AS avg_confidence,
    MIN(timestamp)                 AS first_seen,
    MAX(timestamp)                 AS last_seen
FROM qc_results
WHERE batch_id = :batch_id
GROUP BY defect_type, severity
ORDER BY total DESC;


-- 10. Decision history for a batch (timeline view)
SELECT
    d.decision_id,
    d.recommended_action,
    d.status,
    d.reasoning,
    d.created_at
FROM decision_log d
WHERE d.batch_id = :batch_id
ORDER BY d.created_at;


-- 11. All food_safety events ever (compliance log)
SELECT
    q.result_id,
    q.batch_id,
    b.line_id,
    q.defect_type,
    q.confidence_score,
    q.timestamp,
    b.sku_id,
    b.customer_id
FROM qc_results q
JOIN batches b ON q.batch_id = b.batch_id
WHERE q.severity = 'food_safety'
ORDER BY q.timestamp DESC;


-- ── ANALYTICS ────────────────────────────────────────────────────────────────

-- 12. Override rate — how often humans override agent decisions
SELECT
    recommended_action,
    COUNT(*)                                        AS total_decisions,
    SUM(CASE WHEN status = 'overridden' THEN 1 ELSE 0 END) AS overrides,
    ROUND(100.0 * SUM(CASE WHEN status = 'overridden' THEN 1 ELSE 0 END) / COUNT(*), 1) AS override_pct
FROM decision_log
GROUP BY recommended_action
ORDER BY total_decisions DESC;


-- 13. Defect frequency by type + SKU (last 7 days)
SELECT
    q.sku_id,
    p.name    AS product,
    q.defect_type,
    q.severity,
    COUNT(*)  AS total,
    ROUND(AVG(q.confidence_score), 2) AS avg_confidence
FROM qc_results q
JOIN products p ON q.sku_id = p.sku_id
WHERE q.timestamp >= datetime('now', '-7 days')
GROUP BY q.sku_id, q.defect_type, q.severity
ORDER BY total DESC;


-- ── E2-T3 SIMULATION SUPPORT ─────────────────────────────────────────────────

-- 14. Pick a random in-progress batch for the CV defect simulator
--     → E2-T3 POST /api/sim/next-defect calls this to get a valid context
SELECT
    b.batch_id,
    b.sku_id,
    b.customer_id,
    b.line_id,
    p.name   AS product_name,
    c.name   AS customer_name,
    ROUND(100.0 * b.defect_qty / NULLIF(b.produced_qty, 0), 2) AS current_defect_pct,
    ROUND(cs.max_defect_pct * 100, 2)                          AS sla_threshold_pct
FROM batches b
JOIN products      p  ON b.sku_id      = p.sku_id
JOIN customers     c  ON b.customer_id = c.customer_id
JOIN customer_specs cs ON cs.customer_id = b.customer_id
                      AND cs.sku_id      = b.sku_id
WHERE b.status = 'in_progress'
ORDER BY RANDOM()
LIMIT 1;


-- 15. Live defect rate for a batch vs its customer SLA
--     → returned alongside every simulated event so the UI can show SLA bar
SELECT
    b.batch_id,
    b.line_id,
    b.produced_qty,
    b.defect_qty,
    ROUND(100.0 * b.defect_qty / NULLIF(b.produced_qty, 0), 2) AS defect_pct,
    ROUND(cs.max_defect_pct * 100, 2)                          AS sla_threshold_pct,
    cs.repack_approved,
    cs.b_grade_approved,
    CASE WHEN b.defect_qty * 1.0 / NULLIF(b.produced_qty, 0) >= cs.max_defect_pct
         THEN 1 ELSE 0 END                                     AS sla_breached
FROM batches b
JOIN customer_specs cs ON cs.customer_id = b.customer_id
                      AND cs.sku_id      = b.sku_id
WHERE b.batch_id = :batch_id;
