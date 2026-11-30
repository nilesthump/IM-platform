-- Trusted operating data is provisioned outside the two public operations.
CREATE TABLE registry_keys (
    public_key bytea PRIMARY KEY CHECK (octet_length(public_key) = 32),
    revoked boolean NOT NULL DEFAULT false
);
CREATE TABLE registry_publishers (
    plugin_id text NOT NULL CHECK (length(plugin_id) > 0),
    publisher_id uuid NOT NULL REFERENCES users(user_id),
    public_key bytea NOT NULL REFERENCES registry_keys,
    active boolean NOT NULL DEFAULT true,
    PRIMARY KEY (plugin_id, publisher_id, public_key)
);

ALTER TABLE plugin_artifacts
    ALTER COLUMN backend_hash DROP NOT NULL,
    ADD COLUMN registry_format text NOT NULL DEFAULT '1.0',
    ADD COLUMN execution_type text,
    ADD COLUMN publisher_id uuid,
    ADD COLUMN signer_key bytea,
    ADD COLUMN validator_version text,
    ADD CONSTRAINT registry_published_version UNIQUE (publisher_id,plugin_id,version),
    ADD CONSTRAINT registry_signer FOREIGN KEY (plugin_id,publisher_id,signer_key)
        REFERENCES registry_publishers(plugin_id,publisher_id,public_key),
    ADD CONSTRAINT registry_artifact_shape CHECK ((
        (registry_format = '1.0' AND backend_hash IS NOT NULL AND execution_type IS NULL
         AND publisher_id IS NULL AND signer_key IS NULL AND validator_version IS NULL)
        OR
        (registry_format = '2.0' AND publisher_id IS NOT NULL AND signer_key IS NOT NULL
         AND validator_version = 'registry-2.0.0' AND status = 'VERIFIED'
         AND manifest->>'type' = 'manifest' AND manifest->>'apiVersion' = registry_format
         AND manifest->>'pluginId' = plugin_id AND manifest->>'version' = version
         AND manifest->>'executionType' = execution_type AND manifest->>'signerKey' = encode(signer_key,'base64')
         AND package_hash ~ '^[0-9a-f]{64}$' AND renderer_hash ~ '^[0-9a-f]{64}$'
         AND ((execution_type = 'BUSINESS' AND backend_hash ~ '^[0-9a-f]{64}$' AND manifest ? 'backendEntry')
              OR (execution_type IN ('DECLARATIVE_UI','CUSTOM_UI') AND backend_hash IS NULL
                  AND NOT (manifest ? 'backendEntry'))))
    ) IS TRUE);

-- Existing 0001 protects identity, package/entry hashes and manifest, and rejects deletes.
CREATE FUNCTION registry_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'registry metadata and receipts are immutable';
END $$;
CREATE TRIGGER registry_version_immutable BEFORE UPDATE ON plugin_artifacts
    FOR EACH ROW WHEN ((OLD.registry_format, OLD.execution_type, OLD.publisher_id, OLD.signer_key, OLD.validator_version)
        IS DISTINCT FROM (NEW.registry_format, NEW.execution_type, NEW.publisher_id, NEW.signer_key, NEW.validator_version))
    EXECUTE FUNCTION registry_immutable();

CREATE TABLE registry_receipts (
    actor_id uuid NOT NULL REFERENCES users(user_id),
    request_id uuid NOT NULL,
    plugin_id text NOT NULL,
    version text NOT NULL,
    PRIMARY KEY (actor_id,request_id),
    -- A shared signing key does not entitle a second publisher to a success receipt.
    FOREIGN KEY (actor_id,plugin_id,version) REFERENCES plugin_artifacts(publisher_id,plugin_id,version)
);
CREATE TRIGGER registry_receipt_immutable BEFORE UPDATE OR DELETE ON registry_receipts
    FOR EACH ROW EXECUTE FUNCTION registry_immutable();

CREATE TABLE registry_preview_spaces (
    conversation_id uuid PRIMARY KEY REFERENCES conversations,
    owner_id uuid NOT NULL REFERENCES users(user_id)
);
-- Review is version specific. The platform records the original publisher for old v1 rows.
CREATE TABLE registry_version_access (
    plugin_id text NOT NULL,
    version text NOT NULL,
    publisher_id uuid NOT NULL REFERENCES users(user_id),
    approved_by uuid REFERENCES users(user_id),
    PRIMARY KEY (plugin_id,version),
    FOREIGN KEY (plugin_id,version) REFERENCES plugin_artifacts,
    CHECK (approved_by IS NULL OR approved_by <> publisher_id)
);
CREATE TABLE registry_grants (
    actor_id uuid NOT NULL REFERENCES users(user_id),
    conversation_id uuid NOT NULL REFERENCES conversations,
    plugin_id text NOT NULL,
    version text NOT NULL,
    purpose text NOT NULL CHECK (purpose IN ('PREVIEW','TEST','PUBLIC')),
    granted boolean NOT NULL DEFAULT false,
    invited boolean NOT NULL DEFAULT false,
    consented boolean NOT NULL DEFAULT false,
    PRIMARY KEY (actor_id,conversation_id,plugin_id,version,purpose),
    FOREIGN KEY (plugin_id,version) REFERENCES plugin_artifacts,
    CHECK (purpose = 'TEST' OR (NOT invited AND NOT consented))
);
