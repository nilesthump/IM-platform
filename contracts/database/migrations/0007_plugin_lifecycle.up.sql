-- Allocate source and subscription boundaries only after taking the group row
-- lock. Never infer commit order from the sequence across different groups.
CREATE SEQUENCE plugin_source_order AS bigint NO CYCLE CACHE 1;
ALTER TABLE wasm_event_sources ADD COLUMN source_order bigint;
ALTER TABLE wasm_event_sources ALTER COLUMN source_order SET DEFAULT nextval('plugin_source_order');

-- One immutable acceptance per actor/group/request. A progress change does not
-- replace this receipt. Existing instances have no management row.
CREATE TABLE plugin_operations (
    actor_id uuid NOT NULL REFERENCES users,
    conversation_id uuid NOT NULL,
    request_id uuid NOT NULL,
    plugin_id text NOT NULL,
    revision bigint NOT NULL CHECK (revision BETWEEN 1 AND 9007199254740991),
    command jsonb NOT NULL,
    accepted_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (actor_id, conversation_id, request_id),
    UNIQUE (conversation_id, plugin_id, revision),
    FOREIGN KEY (conversation_id, plugin_id) REFERENCES plugin_instances,
    CHECK ((jsonb_typeof(command) = 'object'
        AND command->>'requestId' = request_id::text
        AND command->'pluginId' = to_jsonb(plugin_id)
        AND command->'expectedRevision' = to_jsonb(revision - 1)
        AND command->>'operation' IN ('INSTALL','ENABLE','DISABLE','UNINSTALL','UPGRADE','ROLLBACK')) IS TRUE)
);

CREATE TABLE plugin_operation_steps (
    step_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    conversation_id uuid NOT NULL,
    plugin_id text NOT NULL,
    revision bigint NOT NULL,
    progress text NOT NULL CHECK (progress IN
        ('PREPARING','DRAINING','CHECKING','SUCCEEDED','FAILED','RECOVERY_REQUIRED')),
    reason text,
    recorded_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (conversation_id, plugin_id, revision)
        REFERENCES plugin_operations(conversation_id, plugin_id, revision),
    CHECK (progress NOT IN ('FAILED','RECOVERY_REQUIRED') OR
        (reason IS NOT NULL AND length(reason) BETWEEN 1 AND 256))
);
CREATE INDEX plugin_step_lookup ON plugin_operation_steps(conversation_id, plugin_id, revision, step_id);
CREATE UNIQUE INDEX plugin_one_completion ON plugin_operation_steps(conversation_id, plugin_id, revision)
    WHERE progress IN ('SUCCEEDED','FAILED');

-- Serialize progress against its receipt so even a late recovery worker
-- cannot append another stage after a terminal result.
CREATE FUNCTION check_plugin_step() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    -- Locking the immutable receipt cannot refresh a transaction-wide snapshot.
    IF current_setting('transaction_isolation') IN ('repeatable read', 'serializable') THEN
        RAISE EXCEPTION 'plugin operation steps cannot use a fixed snapshot';
    END IF;
    PERFORM 1 FROM plugin_operations
        WHERE (conversation_id, plugin_id, revision) = (NEW.conversation_id, NEW.plugin_id, NEW.revision)
        FOR UPDATE;
    IF EXISTS (SELECT FROM plugin_operation_steps
        WHERE (conversation_id, plugin_id, revision) = (NEW.conversation_id, NEW.plugin_id, NEW.revision)
          AND progress IN ('SUCCEEDED','FAILED')) THEN
        RAISE EXCEPTION 'plugin operation already completed';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER plugin_step_before_completion BEFORE INSERT ON plugin_operation_steps
    FOR EACH ROW EXECUTE FUNCTION check_plugin_step();

CREATE FUNCTION reject_plugin_operation_mutation() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'plugin operations and audit steps are immutable';
END $$;
CREATE TRIGGER plugin_receipt_immutable BEFORE UPDATE OR DELETE ON plugin_operations
    FOR EACH ROW EXECUTE FUNCTION reject_plugin_operation_mutation();
CREATE TRIGGER plugin_step_immutable BEFORE UPDATE OR DELETE ON plugin_operation_steps
    FOR EACH ROW EXECUTE FUNCTION reject_plugin_operation_mutation();

-- The single claim slot represents one accepted call, even if a host loses
-- contact. A pending transition blocks new calls, not the prior call's result.
CREATE TABLE plugin_lifecycle (
    conversation_id uuid NOT NULL,
    plugin_id text NOT NULL,
    revision bigint NOT NULL CHECK (revision BETWEEN 1 AND 9007199254740991),
    operation_revision bigint NOT NULL CHECK (operation_revision <= revision),
    pending boolean NOT NULL,
    retained_purpose text CHECK (retained_purpose IN ('PREVIEW','TEST','PUBLIC')),
    snapshot jsonb,
    claim_event uuid,
    claim_version text,
    claim_revision bigint,
    PRIMARY KEY (conversation_id, plugin_id),
    FOREIGN KEY (conversation_id, plugin_id, operation_revision)
        REFERENCES plugin_operations(conversation_id, plugin_id, revision),
    FOREIGN KEY (claim_event, conversation_id) REFERENCES wasm_event_sources(event_id, conversation_id),
    FOREIGN KEY (plugin_id, claim_version) REFERENCES plugin_artifacts,
    CHECK (num_nonnulls(claim_event, claim_version, claim_revision) IN (0, 3)),
    CHECK (claim_revision BETWEEN 1 AND revision),
    CHECK (snapshot IS NULL OR (pending AND claim_event IS NULL AND jsonb_typeof(snapshot) = 'object'))
);

-- A continuous subscription retains its original lower bound across an
-- upgrade. Removing and later granting the permission starts a new interval.
CREATE TABLE plugin_subscriptions (
    conversation_id uuid NOT NULL,
    plugin_id text NOT NULL,
    event_type text NOT NULL CHECK (event_type IN ('message.created','member.joined','plugin.lifecycle')),
    after_order bigint NOT NULL DEFAULT nextval('plugin_source_order') CHECK (after_order > 0),
    PRIMARY KEY (conversation_id, plugin_id, event_type),
    FOREIGN KEY (conversation_id, plugin_id) REFERENCES plugin_lifecycle
);
