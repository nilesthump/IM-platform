-- Hold these locks through the migration transaction, including the guard.
LOCK TABLE plugin_artifacts, plugin_subscriptions, wasm_action_attempts,
    wasm_action_receipts, poll_votes, poll_vote_attempts, outbox_events IN ACCESS EXCLUSIVE MODE;
DO $$ BEGIN
    IF EXISTS (SELECT FROM plugin_artifacts WHERE registry_format = '2.2')
       OR EXISTS (SELECT FROM poll_votes)
       OR EXISTS (SELECT FROM poll_vote_attempts)
       OR EXISTS (SELECT FROM plugin_subscriptions WHERE event_type = 'poll.vote')
       OR EXISTS (SELECT FROM outbox_events WHERE event_type = 'poll.vote')
       OR EXISTS (SELECT FROM wasm_action_attempts WHERE action IN ('send_plugin_message','record_vote'))
       OR EXISTS (SELECT FROM wasm_action_receipts WHERE action IN ('send_plugin_message','record_vote')) THEN
        RAISE EXCEPTION '0008 rollback would discard Registry 2.2 or poll data';
    END IF;
END $$;
DROP TRIGGER poll_action_binding ON wasm_action_receipts;
DROP FUNCTION check_poll_action();
DROP INDEX poll_one_creation;
DROP TABLE poll_votes;
DROP FUNCTION check_poll_vote();
DROP TABLE poll_vote_attempts;

ALTER TABLE plugin_subscriptions
    DROP CONSTRAINT plugin_subscriptions_event_type_check,
    ADD CHECK (event_type IN ('message.created','member.joined','plugin.lifecycle'));
ALTER TABLE wasm_action_attempts
    DROP CONSTRAINT wasm_action_attempts_action_check,
    ADD CHECK (action IN ('send_message','plugin_state','ui'));
ALTER TABLE wasm_action_receipts
    DROP CONSTRAINT wasm_action_receipts_action_check,
    DROP CONSTRAINT wasm_action_receipts_check,
    ADD CHECK (action IN ('send_message','plugin_state','ui')),
    ADD CONSTRAINT wasm_action_receipts_check CHECK (
        (action = 'send_message' AND message_id IS NOT NULL)
        OR (action <> 'send_message' AND message_id IS NULL));

ALTER TABLE plugin_artifacts
    DROP CONSTRAINT registry_artifact_shape,
    ADD CONSTRAINT registry_artifact_shape CHECK ((
        (registry_format = '1.0' AND backend_hash IS NOT NULL AND execution_type IS NULL
         AND publisher_id IS NULL AND signer_key IS NULL AND validator_version IS NULL)
        OR
        (((registry_format = '2.0' AND validator_version = 'registry-2.0.0')
          OR (registry_format = '2.1' AND validator_version = 'registry-2.1.0'
              AND manifest @> '{"apiVersion":"2.1","minimumHostApi":"1.1"}'::jsonb))
         AND publisher_id IS NOT NULL AND signer_key IS NOT NULL AND status = 'VERIFIED'
         AND manifest->>'type' = 'manifest' AND manifest->>'apiVersion' = registry_format
         AND manifest->>'pluginId' = plugin_id AND manifest->>'version' = version
         AND manifest->>'executionType' = execution_type AND manifest->>'signerKey' = encode(signer_key,'base64')
         AND package_hash ~ '^[0-9a-f]{64}$' AND renderer_hash ~ '^[0-9a-f]{64}$'
         AND ((execution_type = 'BUSINESS' AND backend_hash ~ '^[0-9a-f]{64}$' AND manifest ? 'backendEntry')
              OR (execution_type IN ('DECLARATIVE_UI','CUSTOM_UI') AND backend_hash IS NULL
                  AND NOT (manifest ? 'backendEntry'))))
    ) IS TRUE);
