-- 2.2 is a signed BUSINESS-only addition. Keep the three earlier shapes.
ALTER TABLE plugin_artifacts
    DROP CONSTRAINT registry_artifact_shape,
    ADD CONSTRAINT registry_artifact_shape CHECK ((
        (registry_format = '1.0' AND backend_hash IS NOT NULL AND execution_type IS NULL
         AND publisher_id IS NULL AND signer_key IS NULL AND validator_version IS NULL)
        OR
        (((registry_format = '2.0' AND validator_version = 'registry-2.0.0')
          OR (registry_format = '2.1' AND validator_version = 'registry-2.1.0'
              AND manifest @> '{"apiVersion":"2.1","minimumHostApi":"1.1"}'::jsonb)
          OR (registry_format = '2.2' AND validator_version = 'registry-2.2.0'
              AND execution_type = 'BUSINESS'
              AND manifest @> '{"apiVersion":"2.2","minimumHostApi":"1.2"}'::jsonb))
         AND publisher_id IS NOT NULL AND signer_key IS NOT NULL AND status = 'VERIFIED'
         AND manifest->>'type' = 'manifest' AND manifest->>'apiVersion' = registry_format
         AND manifest->>'pluginId' = plugin_id AND manifest->>'version' = version
         AND manifest->>'executionType' = execution_type AND manifest->>'signerKey' = encode(signer_key,'base64')
         AND package_hash ~ '^[0-9a-f]{64}$' AND renderer_hash ~ '^[0-9a-f]{64}$'
         AND ((execution_type = 'BUSINESS' AND backend_hash ~ '^[0-9a-f]{64}$' AND manifest ? 'backendEntry')
              OR (execution_type IN ('DECLARATIVE_UI','CUSTOM_UI') AND backend_hash IS NULL
                  AND NOT (manifest ? 'backendEntry'))))
    ) IS TRUE);

ALTER TABLE plugin_subscriptions
    DROP CONSTRAINT plugin_subscriptions_event_type_check,
    ADD CHECK (event_type IN ('message.created','member.joined','plugin.lifecycle','poll.vote'));
ALTER TABLE wasm_action_attempts
    DROP CONSTRAINT wasm_action_attempts_action_check,
    ADD CHECK (action IN ('send_message','plugin_state','ui','send_plugin_message','record_vote'));
ALTER TABLE wasm_action_receipts
    DROP CONSTRAINT wasm_action_receipts_action_check,
    DROP CONSTRAINT wasm_action_receipts_check,
    ADD CHECK (action IN ('send_message','plugin_state','ui','send_plugin_message','record_vote')),
    ADD CONSTRAINT wasm_action_receipts_check CHECK (
        (action IN ('send_message','send_plugin_message')) = (message_id IS NOT NULL));

-- An accepted choice is private. It becomes countable only after the bound
-- guest has committed its one matching record_vote Action.
CREATE TABLE poll_votes (
    conversation_id uuid NOT NULL,
    message_id uuid NOT NULL,
    plugin_id text NOT NULL,
    version text NOT NULL,
    actor_id uuid NOT NULL REFERENCES users,
    request_id uuid NOT NULL,
    choice smallint NOT NULL CHECK (choice IN (0,1)),
    event_id uuid NOT NULL UNIQUE,
    PRIMARY KEY (message_id, actor_id),
    UNIQUE (actor_id, conversation_id, request_id),
    FOREIGN KEY (message_id, conversation_id) REFERENCES messages(server_message_id, conversation_id),
    FOREIGN KEY (conversation_id, plugin_id) REFERENCES plugin_instances,
    FOREIGN KEY (plugin_id, version) REFERENCES plugin_artifacts,
    FOREIGN KEY (event_id, conversation_id) REFERENCES wasm_event_sources(event_id, conversation_id)
);

-- No foreign key on the requested group or message. Denied attempts can
-- involve absent or inaccessible targets and must still be audited.
CREATE TABLE poll_vote_attempts (
    attempt_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    recorded_at timestamptz NOT NULL DEFAULT now(),
    actor_id uuid NOT NULL REFERENCES users,
    conversation_id uuid NOT NULL,
    message_id uuid NOT NULL,
    request_id uuid NOT NULL,
    outcome text NOT NULL CHECK (outcome IN ('accepted','replayed','denied','conflict'))
);
CREATE TRIGGER poll_vote_immutable BEFORE UPDATE OR DELETE ON poll_votes
    FOR EACH ROW EXECUTE FUNCTION wasm_history_immutable();
CREATE TRIGGER poll_attempt_immutable BEFORE UPDATE OR DELETE ON poll_vote_attempts
    FOR EACH ROW EXECUTE FUNCTION wasm_history_immutable();

CREATE UNIQUE INDEX poll_one_creation ON wasm_action_receipts(message_id) WHERE action = 'send_plugin_message';

CREATE FUNCTION check_poll_vote() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NOT EXISTS (
        SELECT FROM wasm_action_receipts r
        JOIN plugin_instances i USING (conversation_id, plugin_id)
        WHERE r.message_id = NEW.message_id AND r.action = 'send_plugin_message'
          AND r.conversation_id = NEW.conversation_id AND r.plugin_id = NEW.plugin_id AND r.version = NEW.version
          AND i.status = 'ENABLED' AND i.active_version = r.version
    ) OR NOT EXISTS (
        SELECT FROM wasm_event_sources s JOIN outbox_events o USING (event_id, conversation_id)
        WHERE s.event_id = NEW.event_id AND s.conversation_id = NEW.conversation_id AND s.actor_id = NEW.actor_id
          AND o.event_type = 'poll.vote' AND o.aggregate_id = NEW.message_id AND o.payload = '{}'::jsonb
    ) THEN
        RAISE EXCEPTION 'poll vote differs from active poll or private event source';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER poll_vote_binding BEFORE INSERT ON poll_votes
    FOR EACH ROW EXECUTE FUNCTION check_poll_vote();

CREATE FUNCTION check_poll_action() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.action = 'send_plugin_message' AND NOT EXISTS (
        SELECT FROM messages m JOIN conversations c USING (conversation_id)
        JOIN plugin_artifacts a ON a.plugin_id = m.plugin_id AND a.version = m.plugin_version
        JOIN wasm_event_sources s ON s.event_id = NEW.event_id AND s.conversation_id = m.conversation_id
        JOIN outbox_events o ON o.event_id = s.event_id AND o.conversation_id = s.conversation_id
        JOIN messages input ON input.server_message_id = o.message_id
        WHERE o.event_type = 'message.created' AND input.kind = 'TEXT' AND NEW.request_id = s.event_id
          AND m.server_message_id = NEW.message_id AND m.conversation_id = NEW.conversation_id
          AND m.kind = 'PLUGIN' AND c.kind = 'GROUP' AND a.registry_format = '2.2'
          AND m.sender_id = s.actor_id AND m.plugin_id = NEW.plugin_id AND m.plugin_version = NEW.version
          AND m.fallback_text = NEW.arguments->>'fallbackText'
    ) THEN
        RAISE EXCEPTION 'poll creation differs from plugin message';
    END IF;
    IF NEW.action = 'record_vote' AND NOT EXISTS (
        SELECT FROM poll_votes v
        WHERE v.event_id = NEW.event_id AND NEW.request_id = v.event_id AND v.conversation_id = NEW.conversation_id
          AND v.plugin_id = NEW.plugin_id AND v.version = NEW.version
          AND NEW.arguments = jsonb_build_object('messageId',v.message_id,'choice',v.choice)
    ) THEN
        RAISE EXCEPTION 'poll result differs from accepted vote';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER poll_action_binding BEFORE INSERT ON wasm_action_receipts
    FOR EACH ROW WHEN (NEW.action IN ('send_plugin_message','record_vote'))
    EXECUTE FUNCTION check_poll_action();
