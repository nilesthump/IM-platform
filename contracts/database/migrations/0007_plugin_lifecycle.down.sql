-- With no accepted operation, no subscription can refer to an order value.
LOCK TABLE wasm_event_sources, plugin_operations, plugin_operation_steps,
    plugin_lifecycle, plugin_subscriptions IN ACCESS EXCLUSIVE MODE;
DO $$ BEGIN
    IF EXISTS (SELECT FROM plugin_operations) THEN
        RAISE EXCEPTION '0007 rollback would discard plugin lifecycle history';
    END IF;
END $$;
DROP TABLE plugin_subscriptions;
DROP TABLE plugin_lifecycle;
DROP TABLE plugin_operation_steps;
DROP TABLE plugin_operations;
DROP FUNCTION check_plugin_step();
DROP FUNCTION reject_plugin_operation_mutation();
ALTER TABLE wasm_event_sources DROP COLUMN source_order;
DROP SEQUENCE plugin_source_order;
