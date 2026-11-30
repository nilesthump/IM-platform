-- Serialize ordinary writers with the precondition and DDL in the runner transaction.
LOCK TABLE plugin_artifacts, registry_receipts, registry_grants, registry_version_access,
    registry_preview_spaces, registry_publishers, registry_keys IN ACCESS EXCLUSIVE MODE;
DO $$ BEGIN
    IF EXISTS (SELECT 1 FROM plugin_artifacts WHERE registry_format <> '1.0')
        OR EXISTS (SELECT 1 FROM registry_receipts)
        OR EXISTS (SELECT 1 FROM registry_grants)
        OR EXISTS (SELECT 1 FROM registry_version_access)
        OR EXISTS (SELECT 1 FROM registry_preview_spaces)
        OR EXISTS (SELECT 1 FROM registry_publishers)
        OR EXISTS (SELECT 1 FROM registry_keys) THEN
        RAISE EXCEPTION '0003 rollback would discard Registry data: stop new writes and retain dual readers';
    END IF;
END $$;
DROP TABLE registry_grants, registry_version_access, registry_preview_spaces, registry_receipts;
DROP TRIGGER registry_version_immutable ON plugin_artifacts;
DROP FUNCTION registry_immutable();
ALTER TABLE plugin_artifacts
    DROP CONSTRAINT registry_signer, DROP CONSTRAINT registry_published_version, DROP CONSTRAINT registry_artifact_shape,
    DROP COLUMN registry_format, DROP COLUMN execution_type, DROP COLUMN publisher_id,
    DROP COLUMN signer_key, DROP COLUMN validator_version, ALTER COLUMN backend_hash SET NOT NULL;
DROP TABLE registry_publishers, registry_keys;
