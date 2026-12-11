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
