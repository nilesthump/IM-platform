-- Core inserts a source binding with the authoritative event in the producer
-- transaction. Historical events have no binding and confer no guest authority.
CREATE TABLE wasm_event_sources (
    event_id uuid PRIMARY KEY REFERENCES outbox_events,
    conversation_id uuid NOT NULL REFERENCES conversations,
    actor_id uuid NOT NULL REFERENCES users,
    UNIQUE (event_id, conversation_id)
);

-- Core supplies the actor for non-message events. For an existing message the
-- database already knows the sender and space; reject contradictory attribution.
CREATE FUNCTION wasm_validate_source() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    source outbox_events%ROWTYPE;
BEGIN
    SELECT * INTO STRICT source FROM outbox_events WHERE event_id = NEW.event_id;
    IF source.conversation_id IS NOT NULL AND source.conversation_id <> NEW.conversation_id THEN
        RAISE EXCEPTION 'WASM source conversation differs from Outbox event';
    END IF;
    IF source.event_type = 'message.created' AND NOT EXISTS (
        SELECT 1 FROM messages WHERE server_message_id = source.message_id
          AND conversation_id = NEW.conversation_id AND sender_id = NEW.actor_id
    ) THEN
        RAISE EXCEPTION 'WASM source actor differs from message sender';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER wasm_source_binding BEFORE INSERT ON wasm_event_sources
    FOR EACH ROW EXECUTE FUNCTION wasm_validate_source();

ALTER TABLE plugin_instances
    ADD COLUMN consecutive_violations smallint NOT NULL DEFAULT 0
        CHECK (consecutive_violations BETWEEN 0 AND 3);

CREATE TABLE wasm_execution_results (
    conversation_id uuid NOT NULL,
    plugin_id text NOT NULL,
    version text NOT NULL,
    event_id uuid NOT NULL,
    outcome text NOT NULL CHECK (outcome IN ('success','timeout','panic','limit')),
    PRIMARY KEY (conversation_id, plugin_id, event_id),
    FOREIGN KEY (event_id, conversation_id) REFERENCES wasm_event_sources(event_id, conversation_id),
    FOREIGN KEY (conversation_id, plugin_id) REFERENCES plugin_instances,
    FOREIGN KEY (plugin_id, version) REFERENCES plugin_artifacts
);

-- The original actor is read through the immutable event binding. Request IDs
-- are scoped to the instance, including across version changes.
CREATE TABLE wasm_action_receipts (
    conversation_id uuid NOT NULL,
    plugin_id text NOT NULL,
    request_id uuid NOT NULL,
    version text NOT NULL,
    event_id uuid NOT NULL,
    action text NOT NULL CHECK (action IN ('send_message','plugin_state','ui')),
    arguments jsonb NOT NULL CHECK (jsonb_typeof(arguments) = 'object'),
    message_id uuid,
    PRIMARY KEY (conversation_id, plugin_id, request_id),
    FOREIGN KEY (event_id, conversation_id) REFERENCES wasm_event_sources(event_id, conversation_id),
    FOREIGN KEY (conversation_id, plugin_id) REFERENCES plugin_instances,
    FOREIGN KEY (plugin_id, version) REFERENCES plugin_artifacts,
    FOREIGN KEY (message_id, conversation_id) REFERENCES messages(server_message_id, conversation_id),
    CHECK ((action = 'send_message' AND message_id IS NOT NULL)
        OR (action <> 'send_message' AND message_id IS NULL))
);

-- An unauthorized or conflicting attempt also has an audit row. It need not
-- have (and must not create) a success receipt.
CREATE TABLE wasm_action_attempts (
    attempt_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    recorded_at timestamptz NOT NULL DEFAULT now(),
    conversation_id uuid NOT NULL,
    plugin_id text NOT NULL,
    version text NOT NULL,
    event_id uuid NOT NULL,
    request_id uuid NOT NULL,
    action text NOT NULL CHECK (action IN ('send_message','plugin_state','ui')),
    outcome text NOT NULL CHECK (outcome IN ('committed','replayed','denied','invalid','conflict','limit','unavailable_slot')),
    FOREIGN KEY (event_id, conversation_id) REFERENCES wasm_event_sources(event_id, conversation_id),
    FOREIGN KEY (conversation_id, plugin_id) REFERENCES plugin_instances,
    FOREIGN KEY (plugin_id, version) REFERENCES plugin_artifacts
);

CREATE FUNCTION wasm_history_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'WASM execution history is immutable';
END $$;
CREATE TRIGGER wasm_source_immutable BEFORE UPDATE OR DELETE ON wasm_event_sources
    FOR EACH ROW EXECUTE FUNCTION wasm_history_immutable();
CREATE TRIGGER wasm_result_immutable BEFORE UPDATE OR DELETE ON wasm_execution_results
    FOR EACH ROW EXECUTE FUNCTION wasm_history_immutable();
CREATE TRIGGER wasm_receipt_immutable BEFORE UPDATE OR DELETE ON wasm_action_receipts
    FOR EACH ROW EXECUTE FUNCTION wasm_history_immutable();
CREATE TRIGGER wasm_attempt_immutable BEFORE UPDATE OR DELETE ON wasm_action_attempts
    FOR EACH ROW EXECUTE FUNCTION wasm_history_immutable();
