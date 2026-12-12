-- An absent row means revision zero. Clearing a selection keeps its revision.
CREATE TABLE group_presentations (
    conversation_id uuid PRIMARY KEY REFERENCES conversations,
    revision bigint NOT NULL CHECK (revision BETWEEN 1 AND 9007199254740991),
    plugin_id text,
    version text,
    purpose text CHECK (purpose IN ('PREVIEW', 'TEST', 'PUBLIC')),
    CHECK ((plugin_id IS NULL) = (purpose IS NULL)),
    FOREIGN KEY (conversation_id, plugin_id) REFERENCES plugin_instances(conversation_id, plugin_id),
    FOREIGN KEY (plugin_id, version) REFERENCES plugin_artifacts(plugin_id, version) MATCH FULL
);

-- Receipts compare client input. Purpose is a trusted installation fact, not request data.
CREATE TABLE group_presentation_receipts (
    actor_id uuid NOT NULL REFERENCES users(user_id),
    conversation_id uuid NOT NULL REFERENCES conversations,
    request_id uuid NOT NULL,
    expected_revision bigint NOT NULL CHECK (expected_revision BETWEEN 0 AND 9007199254740991),
    plugin_id text,
    version text,
    revision bigint NOT NULL CHECK (revision BETWEEN 0 AND 9007199254740991),
    PRIMARY KEY (actor_id, conversation_id, request_id),
    CHECK (revision IN (expected_revision, expected_revision + 1)),
    FOREIGN KEY (plugin_id, version) REFERENCES plugin_artifacts(plugin_id, version) MATCH FULL
);

CREATE FUNCTION reject_presentation_receipt_mutation() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'group presentation receipts are immutable';
END $$;
CREATE TRIGGER group_presentation_receipt_immutable
    BEFORE UPDATE OR DELETE ON group_presentation_receipts
    FOR EACH ROW EXECUTE FUNCTION reject_presentation_receipt_mutation();
