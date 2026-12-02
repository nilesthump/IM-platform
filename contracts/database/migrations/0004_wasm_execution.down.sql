-- The runner holds its migration lock. Block ordinary writes during the guard.
LOCK TABLE plugin_instances, wasm_event_sources, wasm_execution_results,
    wasm_action_receipts, wasm_action_attempts IN ACCESS EXCLUSIVE MODE;
DO $$ BEGIN
    IF EXISTS (SELECT 1 FROM wasm_event_sources)
        OR EXISTS (SELECT 1 FROM wasm_execution_results)
        OR EXISTS (SELECT 1 FROM wasm_action_receipts)
        OR EXISTS (SELECT 1 FROM wasm_action_attempts)
        OR EXISTS (SELECT 1 FROM plugin_instances WHERE consecutive_violations <> 0) THEN
        RAISE EXCEPTION '0004 rollback would discard WASM execution history or breaker state';
    END IF;
END $$;
DROP TABLE wasm_action_attempts, wasm_action_receipts, wasm_execution_results, wasm_event_sources;
DROP FUNCTION wasm_history_immutable();
DROP FUNCTION wasm_validate_source();
ALTER TABLE plugin_instances DROP COLUMN consecutive_violations;
