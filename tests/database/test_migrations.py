"""PostgreSQL integration tests. Set DB_TEST_ENABLE=1 for a disposable database."""
from __future__ import annotations

import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import unittest
import uuid

ROOT = pathlib.Path(__file__).resolve().parents[2]
RUNNER = ROOT / "contracts" / "database" / "migrate.py"
UP = ROOT / "contracts" / "database" / "migrations" / "0001_initial.up.sql"


class StaticSchemaTests(unittest.TestCase):
    def test_initial_reversible_migration_and_runner(self):
        self.assertTrue(UP.is_file())
        self.assertTrue(UP.with_name("0001_initial.down.sql").is_file())
        text = UP.read_text(encoding="utf-8")
        for table in ("users", "sessions", "friendships", "conversations",
                      "conversation_members", "messages", "outbox_events",
                      "plugin_artifacts", "plugin_instances", "plugin_kv"):
            self.assertRegex(text, rf"CREATE TABLE {table}\s*\(")
        self.assertIn("UNIQUE (conversation_id, request_id)", text)
        self.assertIn("UNIQUE (conversation_id, seq)", text)
        self.assertIn("PRIMARY KEY (user_id, client_type)", text)
        self.assertIn("PRIMARY KEY (user_low_id, user_high_id)", text)
        self.assertIn("UNIQUE (direct_user_low_id, direct_user_high_id)", text)

    def test_down_requires_explicit_data_loss_acknowledgement(self):
        result = subprocess.run([sys.executable, str(RUNNER), "down"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("--allow-data-loss", result.stderr)


@unittest.skipUnless(os.environ.get("DB_TEST_ENABLE") == "1", "set DB_TEST_ENABLE=1 with a disposable PostgreSQL database")
class PostgreSQLMigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not shutil.which("psql"):
            raise unittest.SkipTest("psql unavailable")
        cls.schema = "db_test_" + uuid.uuid4().hex
        cls.env = os.environ.copy()
        cls.psql(f"CREATE SCHEMA {cls.schema};", env=cls.env)
        cls.env["PGOPTIONS"] = f"-c search_path={cls.schema}"

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "schema"):
            cls.psql(f"DROP SCHEMA {cls.schema} CASCADE;", env=os.environ.copy())

    @classmethod
    def psql(cls, sql, env=None):
        result = subprocess.run(["psql", "-X", "-v", "ON_ERROR_STOP=1", "-q", "-A", "-t"],
                                input=sql, text=True, capture_output=True, env=env or cls.env)
        if result.returncode:
            raise AssertionError(result.stderr)
        return result.stdout.strip()

    def migrate(self, *args):
        result = subprocess.run([sys.executable, str(RUNNER), *args],
                                text=True, capture_output=True, env=self.env)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_forward_uniqueness_and_rollback(self):
        self.migrate("up")
        self.assertIn("already applied", self.migrate("up"))
        self.assertIn("applied", self.migrate("status"))
        # Every rejected insert is executed in its own PL/pgSQL exception block;
        # the expected constraint error is caught without aborting the suite.
        sql = """
        INSERT INTO users(user_id, username, display_name, password_hash) VALUES
          ('00000000-0000-0000-0000-000000000001','alice','Alice','hashed'),
          ('00000000-0000-0000-0000-000000000002','bob','Bob','hashed');
        INSERT INTO sessions(user_id, client_type, session_id, session_epoch, refresh_token_hash, status, device_id, expires_at)
          VALUES ('00000000-0000-0000-0000-000000000001','WEB','00000000-0000-0000-0000-000000000011',1,'hashed','ACTIVE','browser',now()+interval '1 day');
        DO $$ BEGIN
          INSERT INTO sessions(user_id, client_type, session_id, session_epoch, refresh_token_hash, status, device_id, expires_at)
            VALUES ('00000000-0000-0000-0000-000000000001','WEB','00000000-0000-0000-0000-000000000012',2,'hashed','ACTIVE','browser',now()+interval '1 day');
          RAISE EXCEPTION 'duplicate session slot accepted';
        EXCEPTION WHEN unique_violation THEN NULL; END $$;
        INSERT INTO conversations(conversation_id,kind,direct_user_low_id,direct_user_high_id,created_by)
          VALUES ('00000000-0000-0000-0000-000000000021','DIRECT','00000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-000000000002','00000000-0000-0000-0000-000000000001');
        DO $$ BEGIN
          INSERT INTO conversations(conversation_id,kind,direct_user_low_id,direct_user_high_id,created_by)
            VALUES ('00000000-0000-0000-0000-000000000022','DIRECT','00000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-000000000002','00000000-0000-0000-0000-000000000001');
          RAISE EXCEPTION 'duplicate direct pair accepted';
        EXCEPTION WHEN unique_violation THEN NULL; END $$;
        DO $$ BEGIN
          INSERT INTO conversations(conversation_id,kind,created_by)
            VALUES ('00000000-0000-0000-0000-000000000023','GROUP','00000000-0000-0000-0000-000000000001');
          RAISE EXCEPTION 'GROUP without create request accepted';
        EXCEPTION WHEN check_violation THEN NULL; END $$;
        INSERT INTO conversations(conversation_id,kind,created_by,group_create_request_id)
          VALUES ('00000000-0000-0000-0000-000000000023','GROUP','00000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-000000000024');
        DO $$ BEGIN
          INSERT INTO conversations(conversation_id,kind,created_by,group_create_request_id)
            VALUES ('00000000-0000-0000-0000-000000000025','GROUP','00000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-000000000024');
          RAISE EXCEPTION 'duplicate GROUP create accepted';
        EXCEPTION WHEN unique_violation THEN NULL; END $$;
        INSERT INTO friendships(user_low_id,user_high_id,direct_conversation_id)
          VALUES ('00000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-000000000002','00000000-0000-0000-0000-000000000021');
        DO $$ BEGIN
          INSERT INTO friendships(user_low_id,user_high_id,direct_conversation_id)
            VALUES ('00000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-000000000002','00000000-0000-0000-0000-000000000021');
          RAISE EXCEPTION 'duplicate friendship accepted';
        EXCEPTION WHEN unique_violation THEN NULL; END $$;
        DO $$ BEGIN
          INSERT INTO friendships(user_low_id,user_high_id,direct_conversation_id)
            VALUES ('00000000-0000-0000-0000-000000000002','00000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-000000000021');
          RAISE EXCEPTION 'reverse friendship accepted';
        EXCEPTION WHEN check_violation THEN NULL; END $$;
        INSERT INTO messages(server_message_id,conversation_id,sender_id,request_id,seq,kind,text_body)
          VALUES ('00000000-0000-0000-0000-000000000031','00000000-0000-0000-0000-000000000021','00000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-000000000041',1,'TEXT','hello');
        DO $$ BEGIN
          INSERT INTO messages(server_message_id,conversation_id,sender_id,request_id,seq,kind,text_body)
            VALUES ('00000000-0000-0000-0000-000000000032','00000000-0000-0000-0000-000000000021','00000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-000000000041',2,'TEXT','retry');
          RAISE EXCEPTION 'duplicate request accepted';
        EXCEPTION WHEN unique_violation THEN NULL; END $$;
        DO $$ BEGIN
          INSERT INTO messages(server_message_id,conversation_id,sender_id,request_id,seq,kind,text_body)
            VALUES ('00000000-0000-0000-0000-000000000032','00000000-0000-0000-0000-000000000021','00000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-000000000042',1,'TEXT','other');
          RAISE EXCEPTION 'duplicate seq accepted';
        EXCEPTION WHEN unique_violation THEN NULL; END $$;
        INSERT INTO outbox_events(event_id,aggregate_type,aggregate_id,event_type,conversation_id,message_id,payload)
          VALUES ('00000000-0000-0000-0000-000000000051','Message','00000000-0000-0000-0000-000000000031','message.created','00000000-0000-0000-0000-000000000021','00000000-0000-0000-0000-000000000031','{}');
        DO $$ BEGIN
          INSERT INTO outbox_events(event_id,aggregate_type,aggregate_id,event_type,conversation_id,message_id,payload)
            VALUES ('00000000-0000-0000-0000-000000000052','Message','00000000-0000-0000-0000-000000000031','message.created','00000000-0000-0000-0000-000000000021','00000000-0000-0000-0000-000000000031','{}');
          RAISE EXCEPTION 'duplicate outbox event accepted';
        EXCEPTION WHEN unique_violation THEN NULL; END $$;
        INSERT INTO plugin_artifacts(plugin_id,version,package_hash,backend_hash,renderer_hash,manifest,status)
          VALUES ('echo','1','p','b','r','{}','VERIFIED');
        DO $$ BEGIN
          INSERT INTO plugin_artifacts(plugin_id,version,package_hash,backend_hash,renderer_hash,manifest,status)
            VALUES ('echo','1','changed','b','r','{}','VERIFIED');
          RAISE EXCEPTION 'duplicate artifact identity accepted';
        EXCEPTION WHEN unique_violation THEN NULL; END $$;
        DO $$ BEGIN
          UPDATE plugin_artifacts SET renderer_hash='changed' WHERE plugin_id='echo';
          RAISE EXCEPTION 'mutable artifact accepted';
        EXCEPTION WHEN raise_exception THEN
          IF SQLERRM = 'mutable artifact accepted' THEN RAISE; END IF;
        END $$;
        DO $$ BEGIN
          DELETE FROM plugin_artifacts WHERE plugin_id='echo';
          RAISE EXCEPTION 'artifact deletion accepted';
        EXCEPTION WHEN raise_exception THEN
          IF SQLERRM = 'artifact deletion accepted' THEN RAISE; END IF;
        END $$;
        """
        self.psql(sql)
        self.migrate('down', '--allow-data-loss')  # 0008
        self.migrate('down', '--allow-data-loss')  # 0007
        self.migrate('down', '--allow-data-loss')  # 0006 has no group presentations or receipts
        self.migrate("down", "--allow-data-loss")  # 0005 has no 2.1 artifacts
        self.migrate("down", "--allow-data-loss")  # 0004 has no WASM history
        self.migrate("down", "--allow-data-loss")  #0003 preserves legacy data
        self.assertEqual(self.psql("SELECT package_hash,backend_hash,renderer_hash FROM plugin_artifacts;"), "p|b|r")
        self.migrate("down", "--allow-data-loss")  #0002 preserves old product rows
        self.assertEqual(self.psql("SELECT count(*) FROM messages;"), "1")
        self.migrate("down", "--allow-data-loss")  #0001 retains historical rollback
        self.assertIn("pending", self.migrate("status"))
        self.assertEqual(self.psql("SELECT to_regclass('users') IS NULL AND to_regclass('messages') IS NULL;"), "t")
        self.migrate("up")
        self.migrate('down', '--allow-data-loss')  # 0008
        self.migrate('down', '--allow-data-loss')  # 0007
        self.migrate('down', '--allow-data-loss')  # 0006 has no group presentations or receipts
        self.migrate("down", "--allow-data-loss")  # 0005 has no 2.1 artifacts
        self.migrate("down", "--allow-data-loss")  # 0004 has no WASM history
        self.migrate("down", "--allow-data-loss")
        self.migrate("down", "--allow-data-loss")
        self.migrate("down", "--allow-data-loss")


class OrderedMigrationStaticTests(unittest.TestCase):
    def test_ordered_plan_keeps_historical_checksum_and_one_locked_transaction(self):
        import importlib.util
        import hashlib
        spec = importlib.util.spec_from_file_location('group_migration_runner', RUNNER)
        runner = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(runner)
        self.assertEqual(runner.VERSIONS, ('0001_initial','0002_group_operations','0003_plugin_registry','0004_wasm_execution','0005_registry_2_1','0006_group_presentation','0007_plugin_lifecycle','0008_plugin_polls'))
        # This is the historical text checksum, including universal-newline
        # normalization; the tracked0001 files themselves are not rewritten.
        historical = 'e62294fdbdc5346c3a7b88b33777c50941a9b30df6bc6fa6e5f5b031bb11d098'
        self.assertEqual(hashlib.sha256(UP.read_text(encoding='utf8').encode('utf8')).hexdigest(),historical)
        self.assertEqual(runner.checksum('0001_initial'),historical)
        sql,versions = runner.transaction('up',{})
        self.assertEqual(versions,list(runner.VERSIONS))
        self.assertEqual(sql.count('BEGIN;'),1)
        self.assertEqual(sql.count('COMMIT;'),1)
        self.assertIn('pg_advisory_xact_lock(481233001)',sql)
        self.assertLess(sql.index('CREATE TABLE users'),sql.index('CREATE TABLE group_operation_receipts'))
        known = {version:runner.checksum(version) for version in runner.VERSIONS}
        down,versions = runner.transaction('down',known)
        self.assertEqual(versions, ['0008_plugin_polls'])
        self.assertIn('DROP TABLE poll_votes', down)
        self.assertNotIn('DROP TABLE plugin_operations', down)
        del known['0008_plugin_polls']
        down,versions = runner.transaction('down',known)
        self.assertEqual(versions, ['0007_plugin_lifecycle'])
        self.assertIn('DROP TABLE plugin_operations', down)
        self.assertNotIn('DROP TABLE group_presentations', down)
        del known['0007_plugin_lifecycle']
        down,versions = runner.transaction('down',known)
        self.assertEqual(versions, ['0006_group_presentation'])
        self.assertIn('DROP TABLE group_presentation_receipts', down)
        self.assertIn('DROP TABLE group_presentations', down)
        self.assertNotIn('DROP CONSTRAINT registry_artifact_shape', down)
        del known['0006_group_presentation']
        down,versions = runner.transaction('down',known)
        self.assertEqual(versions,['0005_registry_2_1'])
        self.assertIn('DROP CONSTRAINT registry_artifact_shape',down)
        del known['0005_registry_2_1']
        down,versions = runner.transaction('down',known)
        self.assertEqual(versions,['0004_wasm_execution'])
        self.assertIn('DROP TABLE wasm_action_attempts',down)
        self.assertNotIn('DROP TABLE registry_publishers',down)
        del known['0004_wasm_execution']
        down,versions = runner.transaction('down',known)
        self.assertEqual(versions,['0003_plugin_registry'])
        self.assertIn('DROP TABLE registry_publishers',down)
        self.assertNotIn('DROP TABLE group_operation_receipts',down)
        del known['0003_plugin_registry']
        down,versions = runner.transaction('down',known)
        self.assertEqual(versions,['0002_group_operations'])
        self.assertIn('DROP TABLE group_operation_receipts',down)
        self.assertNotIn('DROP TABLE users',down)
        with self.assertRaises(RuntimeError):runner.validate_ledger({'0002_group_operations':runner.checksum('0002_group_operations')})
        with self.assertRaises(RuntimeError):runner.validate_ledger({'0001_initial':'wrong'})


@unittest.skipUnless(os.environ.get('DB_TEST_ENABLE') == '1', 'set DB_TEST_ENABLE=1 with a disposable PostgreSQL database')
class GroupMigrationPostgreSQLTests(unittest.TestCase):
    def setUp(self):
        if not shutil.which('psql'):
            self.fail('DB_TEST_ENABLE=1 requires a real psql client')
        self.schema='group_db_test_'+uuid.uuid4().hex
        self.env=os.environ.copy()
        self.psql('CREATE SCHEMA '+self.schema+';',env=self.env)
        self.addCleanup(self.psql,'DROP SCHEMA '+self.schema+' CASCADE;',self.env.copy())
        self.env=self.env.copy()
        self.env['PGOPTIONS']='-c search_path='+self.schema

    def psql(self,sql,env=None,success=True):
        result=subprocess.run(['psql','-X','-v','ON_ERROR_STOP=1','-q','-A','-t'],input=sql,text=True,capture_output=True,env=env or self.env)
        if success:self.assertEqual(result.returncode,0,result.stderr)
        else:self.assertNotEqual(result.returncode,0,'SQL unexpectedly succeeded')
        return result.stdout.strip() if success else result.stderr

    def migrate(self,*args,success=True):
        result=subprocess.run([sys.executable,str(RUNNER),*args],text=True,capture_output=True,env=self.env)
        if success:self.assertEqual(result.returncode,0,result.stderr)
        else:self.assertNotEqual(result.returncode,0,'migration unexpectedly succeeded')
        return result.stdout if success else result.stderr

    def seed_0001(self):
        import hashlib
        text=UP.read_text(encoding='utf8')
        digest=hashlib.sha256(text.encode('utf8')).hexdigest()
        self.psql(text+f"\nCREATE TABLE schema_migrations(version text PRIMARY KEY,checksum text NOT NULL,applied_at timestamptz NOT NULL DEFAULT now()); INSERT INTO schema_migrations VALUES('0001_initial','{digest}','2001-01-01T00:00:00Z');")
        self.psql("""
        INSERT INTO users(user_id,username,display_name,password_hash) VALUES
          ('10000000-0000-4000-8000-000000000001','alice','Alice','hashed'),
          ('10000000-0000-4000-8000-000000000002','bob','Bob','hashed'),
          ('10000000-0000-4000-8000-000000000003','carol','Carol','hashed');
        INSERT INTO conversations(conversation_id,kind,created_by,direct_user_low_id,direct_user_high_id)
          VALUES('30000000-0000-4000-8000-000000000001','DIRECT','10000000-0000-4000-8000-000000000001','10000000-0000-4000-8000-000000000001','10000000-0000-4000-8000-000000000002');
        INSERT INTO conversation_members(conversation_id,user_id,role) VALUES
          ('30000000-0000-4000-8000-000000000001','10000000-0000-4000-8000-000000000001','OWNER'),
          ('30000000-0000-4000-8000-000000000001','10000000-0000-4000-8000-000000000002','MEMBER');
        INSERT INTO friendships(user_low_id,user_high_id,direct_conversation_id)
          VALUES('10000000-0000-4000-8000-000000000001','10000000-0000-4000-8000-000000000002','30000000-0000-4000-8000-000000000001');
        INSERT INTO messages(server_message_id,conversation_id,sender_id,request_id,seq,kind,text_body)
          VALUES('50000000-0000-4000-8000-000000000001','30000000-0000-4000-8000-000000000001','10000000-0000-4000-8000-000000000001','40000000-0000-4000-8000-000000000001',1,'TEXT','old fixture');
        INSERT INTO outbox_events(event_id,aggregate_type,aggregate_id,event_type,conversation_id,message_id,payload)
          VALUES('60000000-0000-4000-8000-000000000001','Message','50000000-0000-4000-8000-000000000001','message.created','30000000-0000-4000-8000-000000000001','50000000-0000-4000-8000-000000000001','{}');
        """)
        return digest

    def group(self):
        self.psql("""INSERT INTO conversations(conversation_id,kind,created_by,group_create_request_id)
          VALUES('30000000-0000-4000-8000-000000000002','GROUP','10000000-0000-4000-8000-000000000001','40000000-0000-4000-8000-000000000002');""")

    @staticmethod
    def receipt(operation='CREATE',request='40000000-0000-4000-8000-000000000002',targets=None,added=None,conversation='30000000-0000-4000-8000-000000000002'):
        targets=targets or "ARRAY['10000000-0000-4000-8000-000000000002']::uuid[]"
        added=added or "ARRAY['10000000-0000-4000-8000-000000000001','10000000-0000-4000-8000-000000000002']::uuid[]"
        return f"INSERT INTO group_operation_receipts(actor_id,operation,request_id,conversation_id,target_user_ids,added_member_user_ids) VALUES('10000000-0000-4000-8000-000000000001','{operation}','{request}','{conversation}',{targets},{added});"

    def test_empty_database_to_0002_status_repeat_and_staged_rollback(self):
        self.assertEqual(self.migrate('status').count('pending'),8)
        self.migrate('up')
        self.assertEqual(self.migrate('status').count('applied'),8)
        self.assertIn('already applied',self.migrate('up'))
        self.assertEqual(self.psql('SELECT count(*) FROM schema_migrations;'),'8')
        self.migrate('down', '--allow-data-loss')  # 0008
        self.migrate('down', '--allow-data-loss')  # 0007
        self.migrate('down', '--allow-data-loss')  # 0006 has no group presentations or receipts
        self.migrate('down', '--allow-data-loss')  # 0005 has no 2.1 artifacts
        self.migrate('down', '--allow-data-loss')  # 0004 has no WASM history
        self.migrate('down','--allow-data-loss')
        self.assertEqual(self.psql("SELECT to_regclass('registry_keys') IS NULL AND to_regclass('group_operation_receipts') IS NOT NULL;"),'t')
        self.migrate('down','--allow-data-loss')
        self.assertEqual(self.psql("SELECT to_regclass('users') IS NOT NULL AND to_regclass('group_operation_receipts') IS NULL;"),'t')
        self.assertIn('0002_group_operations: pending',self.migrate('status'))
        self.migrate('up')
        self.migrate('down', '--allow-data-loss')  # 0008
        self.migrate('down', '--allow-data-loss')  # 0007
        self.migrate('down', '--allow-data-loss')  # 0006 has no group presentations or receipts
        self.migrate('down', '--allow-data-loss')  # 0005 has no 2.1 artifacts
        self.migrate('down', '--allow-data-loss')  # 0004 has no WASM history
        self.migrate('down','--allow-data-loss')
        self.migrate('down','--allow-data-loss')
        self.migrate('down','--allow-data-loss')
        self.assertEqual(self.psql("SELECT to_regclass('users') IS NULL;"),'t')
        self.assertIn('already rolled back',self.migrate('down','--allow-data-loss'))

    def test_upgrade_preserves_0001_rows_checksum_and_ledger_timestamp(self):
        digest=self.seed_0001()
        before=self.psql("SELECT checksum,applied_at FROM schema_migrations WHERE version='0001_initial';")
        self.migrate('up')
        self.assertEqual(self.psql("SELECT checksum,applied_at FROM schema_migrations WHERE version='0001_initial';"),before)
        self.assertIn(digest,before)
        self.assertEqual(self.psql('SELECT count(*) FROM users;'),'3')
        self.assertEqual(self.psql("SELECT text_body FROM messages;"),'old fixture')
        self.assertEqual(self.psql('SELECT count(*) FROM friendships;'),'1')
        self.assertEqual(self.psql('SELECT count(*) FROM conversation_members;'),'2')
        self.assertEqual(self.psql('SELECT count(*) FROM outbox_events;'),'1')
        self.migrate('down', '--allow-data-loss')  # 0008
        self.migrate('down', '--allow-data-loss')  # 0007
        self.migrate('down', '--allow-data-loss')  # 0006 has no group presentations or receipts
        self.migrate('down', '--allow-data-loss')  # 0005 has no 2.1 artifacts
        self.migrate('down', '--allow-data-loss')  # 0004 has no WASM history
        self.migrate('down','--allow-data-loss')
        self.migrate('down','--allow-data-loss')
        self.assertEqual(self.psql("SELECT text_body FROM messages;"),'old fixture')
        self.migrate('up')

    def test_registry_upgrade_dual_read_immutable_references_and_lossless_rollback(self):
        import json
        self.seed_0001()
        # Seed the historical database and ledger *before* 0003 exists.
        self.migrate('up')
        self.migrate('down', '--allow-data-loss')  # 0008
        self.migrate('down', '--allow-data-loss')  # 0007
        self.migrate('down', '--allow-data-loss')  # 0006 has no group presentations or receipts
        self.migrate('down', '--allow-data-loss')  # 0005 has no 2.1 artifacts
        self.migrate('down', '--allow-data-loss')  # 0004 has no WASM history
        self.migrate('down','--allow-data-loss')
        actor = '10000000-0000-4000-8000-000000000001'
        space = '30000000-0000-4000-8000-000000000001'
        self.psql(f"""
            INSERT INTO plugin_artifacts(plugin_id,version,package_hash,backend_hash,renderer_hash,manifest,status)
                VALUES ('legacy','1','old-p','old-b','old-r','{{}}','VERIFIED');
            INSERT INTO plugin_instances(conversation_id,plugin_id,active_version,desired_version,previous_version,status)
                VALUES ('{space}','legacy','1','1','1','ENABLED');
            INSERT INTO messages(server_message_id,conversation_id,sender_id,request_id,seq,kind,plugin_id,plugin_version,fallback_text)
                VALUES ('50000000-0000-4000-8000-000000000042','{space}','{actor}','40000000-0000-4000-8000-000000000042',2,'PLUGIN','legacy','1','fallback');
        """)
        legacy = self.psql("SELECT package_hash,backend_hash,renderer_hash,manifest FROM plugin_artifacts;")
        ledger = self.psql("SELECT version,checksum,applied_at FROM schema_migrations ORDER BY version;")
        self.migrate('up')
        self.assertEqual(self.psql("SELECT registry_format FROM plugin_artifacts;"),'1.0')
        self.assertEqual(self.psql("SELECT package_hash,backend_hash,renderer_hash,manifest FROM plugin_artifacts;"),legacy)
        self.migrate('down', '--allow-data-loss')  # 0008
        self.migrate('down', '--allow-data-loss')  # 0007
        self.migrate('down', '--allow-data-loss')  # 0006 has no group presentations or receipts
        self.migrate('down', '--allow-data-loss')  # 0005 has no 2.1 artifacts
        self.migrate('down', '--allow-data-loss')  # 0004 has no WASM history
        self.migrate('down','--allow-data-loss')
        self.assertEqual(self.psql("SELECT version,checksum,applied_at FROM schema_migrations ORDER BY version;"),ledger)
        self.migrate('up')
        self.assertIn('check constraint', self.psql("INSERT INTO plugin_artifacts(plugin_id,version,package_hash,renderer_hash,manifest,status) VALUES('broken','1','p','r','{}','VERIFIED');",success=False))

        # Even a pre-provisioned trust row before the first publication is not disposable.
        self.psql("INSERT INTO registry_keys(public_key) VALUES(decode(repeat('ab',32),'hex'));")
        self.migrate('down', '--allow-data-loss')  # 0008
        self.migrate('down', '--allow-data-loss')  # 0007
        self.migrate('down', '--allow-data-loss')  # 0006 has no group presentations or receipts
        self.migrate('down', '--allow-data-loss')  # 0005 has no 2.1 artifacts
        self.migrate('down', '--allow-data-loss')  # 0004 has no WASM history
        self.assertIn('rollback would discard',self.migrate('down','--allow-data-loss',success=False))
        self.assertEqual(self.psql("SELECT count(*) FROM registry_keys;"),'1')

        samples = json.loads((ROOT/'contracts/fixtures/registry/golden.json').read_text(encoding='utf8'))['positive']
        for sample in samples:
            if sample['name'] == 'replacement':
                continue  # This signed input intentionally conflicts with the existing version.
            package = sample['request']['package']
            manifest = package['manifest']
            plugin,version,kind = manifest['pluginId'],manifest['version'],manifest['executionType']
            # SQL literal here only encodes committed, test-owned JSON.
            literal = json.dumps(manifest).replace("'", "''")
            key = "decode('" + manifest['signerKey'] + "','base64')"
            backend = next(("'" + f['sha256'] + "'" for f in package['files'] if f['role']=='BACKEND'), 'NULL')
            receipt = sample['receipt']
            self.psql(f"INSERT INTO registry_keys(public_key) VALUES({key}) ON CONFLICT DO NOTHING; "
                      f"INSERT INTO registry_publishers VALUES('{plugin}','{actor}',{key},true);")
            insert = f"""INSERT INTO plugin_artifacts(plugin_id,version,package_hash,backend_hash,renderer_hash,manifest,status,
                        registry_format,execution_type,publisher_id,signer_key,validator_version)
                    VALUES('{plugin}','{version}','{receipt['packageHash']}',{backend},'{receipt['rendererHash']}',
                        '{literal}','VERIFIED','2.0','{kind}','{actor}',{key},'registry-2.0.0');"""
            invalid_backend = 'NULL' if backend != 'NULL' else "'" + 'b'*64 + "'"
            self.assertIn('registry_artifact_shape', self.psql(insert.replace(','+backend+',',','+invalid_backend+','),success=False))
            self.psql(insert)
            self.assertIn('duplicate key', self.psql(insert.replace(receipt['packageHash'],'0'*64),success=False))
            self.assertIn('immutable', self.psql(f"UPDATE plugin_artifacts SET validator_version='changed' WHERE plugin_id='{plugin}';",success=False))
            self.assertIn('immutable', self.psql(f"UPDATE plugin_artifacts SET package_hash='changed' WHERE plugin_id='{plugin}';",success=False))
            record = f"INSERT INTO registry_receipts VALUES('{actor}','{receipt['requestId']}','{plugin}','{version}');"
            self.psql(record)
            if sample['name'] == 'declarative':
                other = '10000000-0000-4000-8000-000000000002'
                fresh = '40000000-0000-4000-8000-000000000023'
                self.psql(f"INSERT INTO registry_publishers VALUES('{plugin}','{other}',{key},true);")
                # Both actors have an active binding. Only the immutable publisher
                # can persist a success receipt, even for the same exact bytes.
                self.assertEqual(self.psql(f"SELECT publisher_id,package_hash FROM plugin_artifacts "
                                           f"WHERE plugin_id='{plugin}' AND version='{version}';"),
                                 f"{actor}|{receipt['packageHash']}")
                second = record.replace(receipt['requestId'],fresh)
                self.assertIn('foreign key constraint',self.psql(second.replace(actor,other),success=False))
                self.psql(second)
                self.assertEqual(self.psql(f"SELECT actor_id FROM registry_receipts WHERE request_id='{fresh}';"),actor)
            self.assertIn('duplicate key',self.psql(record,success=False))
            self.assertIn('immutable',self.psql("DELETE FROM registry_receipts;",success=False))
        self.assertIn('rollback would discard',self.migrate('down','--allow-data-loss',success=False))
        self.assertEqual(self.psql("SELECT count(*) FROM plugin_artifacts;"),'5')
        self.assertEqual(self.psql("SELECT count(*) FROM registry_receipts;"),'5')
        self.assertEqual(self.psql("SELECT count(*) FROM schema_migrations;"),'3')
        self.assertEqual(self.psql("SELECT version,checksum,applied_at FROM schema_migrations WHERE version < '0003' ORDER BY version;"),ledger)
        self.assertEqual(self.psql("SELECT active_version,desired_version,previous_version FROM plugin_instances;"),'1|1|1')
        self.assertEqual(self.psql("SELECT fallback_text FROM messages WHERE kind='PLUGIN';"),'fallback')

    def test_registry_2_1_upgrade_preserves_history_and_blocks_lossy_rollback(self):
        self.seed_0001()
        self.migrate('up')
        self.migrate('down', '--allow-data-loss')  # 0008
        self.migrate('down', '--allow-data-loss')  # 0007
        self.migrate('down', '--allow-data-loss')  # 0006
        self.migrate('down', '--allow-data-loss')
        self.psql("""
            INSERT INTO registry_keys(public_key) VALUES (decode(repeat('ab',32),'hex'));
            INSERT INTO registry_publishers(plugin_id,publisher_id,public_key)
            SELECT 'surface',user_id,public_key FROM users CROSS JOIN registry_keys WHERE username='alice';
            INSERT INTO plugin_artifacts(plugin_id,version,package_hash,backend_hash,renderer_hash,manifest,status)
            VALUES ('legacy','1','p','b','r','{}','VERIFIED');
        """)
        # Synthetic storage rows exercise the constraint independently of the package verifier.
        def insert(format_id, validator, minimum):
            return f"""
                INSERT INTO plugin_artifacts(plugin_id,version,package_hash,renderer_hash,manifest,
                                             status,registry_format,execution_type,publisher_id,signer_key,validator_version)
                SELECT plugin_id,'{format_id}',repeat('1',64),repeat('2',64),
                       jsonb_build_object('type','manifest','pluginId',plugin_id,'version','{format_id}',
                                          'executionType','DECLARATIVE_UI','signerKey',encode(public_key,'base64'),
                                          'apiVersion','{format_id}','minimumHostApi','{minimum}'),
                       'VERIFIED','{format_id}','DECLARATIVE_UI',publisher_id,public_key,'{validator}'
                FROM registry_publishers;
            """
        old = insert('2.0', 'registry-2.0.0', '1.0')
        new = insert('2.1', 'registry-2.1.0', '1.1')
        self.psql(old)
        self.psql("""
            INSERT INTO plugin_instances(conversation_id,plugin_id,active_version,status)
            SELECT conversation_id,'surface','2.0','ENABLED' FROM conversations;
            INSERT INTO registry_receipts(actor_id,request_id,plugin_id,version)
            SELECT publisher_id,'40000000-0000-4000-8000-000000000088',plugin_id,'2.0' FROM registry_publishers;
        """)
        history = """SELECT to_jsonb(a) FROM plugin_artifacts a WHERE registry_format IN ('1.0','2.0') ORDER BY plugin_id;
                     SELECT to_jsonb(i) FROM plugin_instances i;
                     SELECT to_jsonb(r) FROM registry_receipts r;
                     SELECT to_jsonb(m) FROM schema_migrations m WHERE version < '0005' ORDER BY version;"""
        before = self.psql(history)
        self.assertIn('registry_artifact_shape', self.psql(new, success=False))
        self.migrate('up')
        self.assertEqual(self.psql(history), before)
        self.migrate('down', '--allow-data-loss')  # 0008
        self.migrate('down', '--allow-data-loss')  # 0007
        self.migrate('down', '--allow-data-loss')  # 0006
        self.migrate('down', '--allow-data-loss')
        self.assertEqual(self.psql(history), before)
        self.assertIn('registry_artifact_shape', self.psql(new, success=False))
        self.migrate('up')
        for invalid in (insert('2.1','registry-2.0.0','1.1'), insert('2.1','registry-2.1.0','1.0')):
            self.assertIn('registry_artifact_shape', self.psql(invalid, success=False))
        self.psql(new)
        self.assertIn('immutable', self.psql("UPDATE plugin_artifacts SET manifest='{}' WHERE registry_format='2.1';", success=False))
        self.migrate('down', '--allow-data-loss')  # 0008
        self.migrate('down', '--allow-data-loss')  # 0007
        self.migrate('down', '--allow-data-loss')  # 0006
        self.assertIn('0005 rollback would discard Registry 2.1', self.migrate('down','--allow-data-loss',success=False))
        self.assertIn('0005_registry_2_1: applied', self.migrate('status'))
        self.assertEqual(self.psql("SELECT version,validator_version FROM plugin_artifacts WHERE registry_format='2.1';"), '2.1|registry-2.1.0')
        self.assertEqual(self.psql(history), before)

    def test_poll_audit_alone_prevents_downgrade(self):
        self.seed_0001()
        self.migrate('up')
        self.psql("""INSERT INTO poll_vote_attempts(actor_id,conversation_id,message_id,request_id,outcome)
            SELECT user_id,gen_random_uuid(),gen_random_uuid(),gen_random_uuid(),'denied'
            FROM users WHERE username='bob';""")
        self.assertIn('0008 rollback would discard', self.migrate('down', '--allow-data-loss', success=False))
        self.assertEqual(self.psql('SELECT outcome FROM poll_vote_attempts;'), 'denied')
        self.assertIn('0008_plugin_polls: applied', self.migrate('status'))

    def test_poll_creation_concurrent_ballot_and_bound_vote(self):
        import time
        self.seed_0001()
        self.group()
        self.migrate('up')
        self.migrate('down', '--allow-data-loss')
        group = '30000000-0000-4000-8000-000000000002'
        sender = '10000000-0000-4000-8000-000000000001'
        voter = '10000000-0000-4000-8000-000000000002'
        source, original, message, request = (uuid.uuid4() for _ in range(4))
        self.psql(f"""
            INSERT INTO registry_keys(public_key) VALUES (decode(repeat('ab',32),'hex'));
            INSERT INTO registry_publishers(plugin_id,publisher_id,public_key)
                SELECT 'poll','{sender}',public_key FROM registry_keys;
            INSERT INTO conversation_members(conversation_id,user_id,role)
                VALUES ('{group}','{sender}','OWNER'), ('{group}','{voter}','MEMBER');
            INSERT INTO messages(server_message_id,conversation_id,sender_id,request_id,seq,kind,text_body)
                VALUES ('{original}','{group}','{sender}',gen_random_uuid(),1,'TEXT','publish');
            INSERT INTO outbox_events(event_id,aggregate_type,aggregate_id,event_type,conversation_id,message_id,payload)
                VALUES ('{source}','message','{original}','message.created','{group}','{original}','{{}}');
            INSERT INTO wasm_event_sources(event_id,conversation_id,actor_id)
                VALUES ('{source}','{group}','{sender}');
        """)
        # Synthetic rows isolate the migration. Signature verification belongs to Registry.
        artifact = """
            INSERT INTO plugin_artifacts(plugin_id,version,package_hash,backend_hash,renderer_hash,manifest,
                status,registry_format,execution_type,publisher_id,signer_key,validator_version)
            SELECT plugin_id,'1.0.0',repeat('a',64),repeat('b',64),repeat('c',64),
                jsonb_build_object('type','manifest','pluginId',plugin_id,'version','1.0.0',
                    'executionType','BUSINESS','signerKey',encode(public_key,'base64'),
                    'backendEntry','backend/plugin.wasm','apiVersion','2.2','minimumHostApi','1.2'),
                'VERIFIED','2.2','BUSINESS',publisher_id,public_key,'registry-2.2.0' FROM registry_publishers;
        """
        self.assertIn('registry_artifact_shape', self.psql(artifact, success=False))
        history = """SELECT to_jsonb(m) FROM schema_migrations m WHERE version < '0008' ORDER BY version;
                     SELECT to_jsonb(s) FROM wasm_event_sources s;"""
        before = self.psql(history)
        self.migrate('up')
        self.assertEqual(self.psql(history), before)
        for bad in (artifact.replace('1.2', '1.1'), artifact.replace('registry-2.2.0', 'registry-2.1.0'),
                    artifact.replace('BUSINESS', 'CUSTOM_UI').replace("repeat('b',64)", 'NULL')
                    .replace("'backendEntry','backend/plugin.wasm',", '')):
            self.assertIn('registry_artifact_shape', self.psql(bad, success=False))
        self.psql(artifact)
        self.assertIn('0008 rollback would discard', self.migrate('down', '--allow-data-loss', success=False))
        self.psql(f"""
            INSERT INTO plugin_instances(conversation_id,plugin_id,active_version,status)
                VALUES ('{group}','poll','1.0.0','ENABLED');
            INSERT INTO messages(server_message_id,conversation_id,sender_id,request_id,seq,kind,
                plugin_id,plugin_version,fallback_text)
                VALUES ('{message}','{group}','{sender}','{request}',2,'PLUGIN','poll','1.0.0','Lunch?');
        """)
        create = f"""INSERT INTO wasm_action_receipts
            (conversation_id,plugin_id,version,event_id,request_id,action,arguments,message_id)
            VALUES ('{group}','poll','1.0.0','{source}','{source}','send_plugin_message',
                '{{"question":"Lunch?","options":["Yes","No"],"fallbackText":"Lunch?"}}','{message}');"""
        self.assertIn('poll creation differs', self.psql(create.replace('Lunch?', 'Other?'), success=False))
        def extra_source():
            another = uuid.uuid4()
            self.psql(f"""INSERT INTO messages(server_message_id,conversation_id,sender_id,request_id,seq,kind,text_body)
                          SELECT gen_random_uuid(),'{group}','{sender}',gen_random_uuid(),max(seq)+1,'TEXT','publish'
                          FROM messages WHERE conversation_id='{group}';
                          INSERT INTO outbox_events(event_id,aggregate_type,aggregate_id,event_type,conversation_id,message_id,payload)
                          SELECT '{another}','message',server_message_id,'message.created','{group}',server_message_id,'{{}}'
                          FROM messages WHERE conversation_id='{group}' ORDER BY seq DESC LIMIT 1;
                          INSERT INTO wasm_event_sources(event_id,conversation_id,actor_id)
                          VALUES ('{another}','{group}','{sender}');""")
            return another

        self.assertIn('poll creation differs', self.psql(create.replace(str(source), str(request), 1), success=False))
        self.psql(create)
        other_source = extra_source()
        self.assertIn('poll_one_creation', self.psql(create.replace(str(source), str(other_source)), success=False))

        def ballot(event, rid, member, choice):
            return f"""
                INSERT INTO outbox_events(event_id,aggregate_type,aggregate_id,event_type,conversation_id,payload)
                    VALUES ('{event}','plugin','{message}','poll.vote','{group}','{{}}');
                INSERT INTO wasm_event_sources(event_id,conversation_id,actor_id)
                    VALUES ('{event}','{group}','{member}');
                INSERT INTO poll_votes(conversation_id,message_id,plugin_id,version,actor_id,request_id,choice,event_id)
                    VALUES ('{group}','{message}','poll','1.0.0','{member}','{rid}',{choice},'{event}');
                INSERT INTO poll_vote_attempts(actor_id,conversation_id,message_id,request_id,outcome)
                    VALUES ('{member}','{group}','{message}','{rid}','accepted');"""

        event, rid = uuid.uuid4(), uuid.uuid4()
        vote = ballot(event, rid, voter, 1)
        for bad, reason in ((vote.replace(voter, sender, 1), 'poll vote differs'),
                            (vote.replace("'poll.vote'", "'plugin.lifecycle'"), 'poll vote differs'),
                            (vote.replace("'{}'", """'{"choice":1}'"""), 'poll vote differs'),
                            (vote.replace("'1.0.0'", "'2.0.0'"), 'poll vote differs'),
                            (ballot(event, rid, voter, 2), 'poll_votes_choice_check'),
                            (vote.replace("'accepted'", "'bogus'"), 'poll_vote_attempts_outcome_check')):
            self.assertIn(reason, self.psql('BEGIN;' + bad + 'COMMIT;', success=False))
        self.assertEqual(self.psql("SELECT count(*) FROM outbox_events WHERE event_type='poll.vote';"), '0')

        # Hold a successful acceptance open until the competing writer actually blocks.
        def connection():
            process = subprocess.Popen(['psql','-X','-v','ON_ERROR_STOP=1','-qAt'], text=True,
                                       stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                       stderr=subprocess.PIPE, env=self.env)
            self.addCleanup(self.cleanup_process, process)
            return process

        first, second = connection(), connection()
        first.stdin.write("BEGIN;" + vote + "SELECT pg_backend_pid();\n")
        first.stdin.flush()
        pid = int(first.stdout.readline())
        second.stdin.write('BEGIN;' + ballot(uuid.uuid4(), uuid.uuid4(), voter, 0) + 'COMMIT;\n')
        second.stdin.flush()
        deadline = time.monotonic() + 10
        while self.psql(f"SELECT count(*) FROM pg_stat_activity WHERE {pid}=ANY(pg_blocking_pids(pid));") == '0':
            self.assertLess(time.monotonic(), deadline, 'second vote did not block')
            time.sleep(0.05)
        _, error = first.communicate('COMMIT;\n', timeout=10)
        self.assertEqual(first.returncode, 0, error)
        _, error = second.communicate(timeout=10)
        self.assertEqual(second.returncode, 3, error)
        self.assertIn('poll_votes_pkey', error)
        self.assertEqual(self.psql("SELECT count(*) FROM outbox_events WHERE event_type='poll.vote';"), '1')
        self.assertEqual(self.psql("SELECT actor_id,choice FROM poll_votes;"), f'{voter}|1')
        # Reusing this member's HTTP identity for another valid poll must
        # conflict even though the member has not voted on that message yet.
        other, send_request = uuid.uuid4(), uuid.uuid4()
        self.psql(f"""INSERT INTO messages(server_message_id,conversation_id,sender_id,request_id,seq,kind,
                        plugin_id,plugin_version,fallback_text)
                      VALUES ('{other}','{group}','{sender}','{send_request}',4,'PLUGIN','poll','1.0.0','Lunch?');"""
                  + create.replace(str(source), str(other_source)).replace(str(message), str(other)))
        reuse = ballot(uuid.uuid4(), rid, voter, 0).replace(str(message), str(other))
        self.assertIn('poll_votes_actor_id_conversation_id_request_id_key',
                      self.psql('BEGIN;' + reuse + 'COMMIT;', success=False))
        # Different members may legitimately choose the same HTTP request ID.
        self.psql('BEGIN;' + ballot(uuid.uuid4(), rid, sender, 0) + 'COMMIT;')
        complete = f"""INSERT INTO wasm_action_receipts
            (conversation_id,plugin_id,version,event_id,request_id,action,arguments)
            VALUES ('{group}','poll','1.0.0','{event}','{event}','record_vote',
                    '{{"messageId":"{message}","choice":1}}');"""
        self.assertIn('poll result differs', self.psql(complete.replace('choice":1', 'choice":0'), success=False))
        self.assertIn('poll result differs', self.psql(complete.replace(f"'{event}','record_vote'",
                                                                      f"'{rid}','record_vote'"), success=False))
        total = """SELECT count(*) FROM poll_votes JOIN wasm_action_receipts USING (event_id)
                   WHERE action='record_vote';"""
        self.assertEqual(self.psql(total), '0')
        self.psql(complete)
        self.assertIn('duplicate key', self.psql(complete, success=False))
        self.assertEqual(self.psql(total), '1')
        for table in ('poll_votes', 'poll_vote_attempts'):
            self.assertIn('immutable', self.psql(f'DELETE FROM {table};', success=False))
            self.assertIn('immutable', self.psql(f'UPDATE {table} SET actor_id=actor_id;', success=False))

    def test_lifecycle_migration_retains_history_and_guards_paused_operations(self):
        self.seed_0001()
        self.group()
        self.migrate('up')
        self.migrate('down', '--allow-data-loss')  # 0008
        self.migrate('down', '--allow-data-loss')
        self.assertIn('0007_plugin_lifecycle: pending', self.migrate('status'))
        group = '30000000-0000-4000-8000-000000000002'
        actor = '10000000-0000-4000-8000-000000000001'
        request = '40000000-0000-4000-8000-000000000006'
        # Storage-only synthetic rows. No Registry approval or guest execution.
        self.psql("""
            INSERT INTO plugin_artifacts(plugin_id,version,package_hash,backend_hash,renderer_hash,manifest,status)
            VALUES ('old','1','p','b','r','{}','VERIFIED'), ('probe','1','pp','bb','rr','{}','VERIFIED');
            INSERT INTO plugin_instances(conversation_id,plugin_id,active_version,status)
            SELECT conversation_id,'old','1','ENABLED' FROM conversations WHERE kind='GROUP';
            INSERT INTO wasm_event_sources(event_id,conversation_id,actor_id)
            SELECT event_id,conversation_id,'10000000-0000-4000-8000-000000000001' FROM outbox_events;
        """)
        history = """SELECT to_jsonb(i) FROM plugin_instances i WHERE plugin_id='old';
                     SELECT event_id,conversation_id,actor_id FROM wasm_event_sources;
                     SELECT to_jsonb(m) FROM schema_migrations m WHERE version < '0007' ORDER BY version;"""
        before = self.psql(history)
        self.migrate('up')
        self.assertEqual(self.psql(history), before)
        self.assertEqual(self.psql("SELECT source_order IS NULL FROM wasm_event_sources;"), 't')
        self.assertEqual(self.psql("SELECT count(*) FROM plugin_lifecycle;"), '0')
        self.psql(f"""INSERT INTO plugin_instances(conversation_id,plugin_id,active_version,status)
                      VALUES ('{group}','probe','1','ENABLED');""")
        receipt = f"""INSERT INTO plugin_operations(actor_id,conversation_id,request_id,plugin_id,revision,command)
            VALUES ('{actor}','{group}','{request}','probe',1,
            '{{"requestId":"{request}","pluginId":"probe","expectedRevision":0,"operation":"INSTALL",
               "target":{{"version":"1","packageHash":"{'a'*64}","purpose":"TEST","permissions":[]}},
               "confirmRetained":false}}');"""
        self.assertIn('check constraint', self.psql(receipt.replace('"expectedRevision":0', '"expectedRevision":1'), success=False))
        self.assertIn('check constraint', self.psql(receipt.replace('"pluginId":"probe",', ''), success=False))
        self.psql(receipt)
        other = '40000000-0000-4000-8000-000000000007'
        self.assertIn('duplicate key', self.psql(receipt.replace(request, other), success=False))
        self.assertIn('duplicate key', self.psql(receipt.replace("'probe',1,", "'probe',2,").replace(
            '"expectedRevision":0', '"expectedRevision":1'), success=False))
        self.psql(f"""INSERT INTO plugin_lifecycle(conversation_id,plugin_id,revision,operation_revision,pending)
                      VALUES ('{group}','probe',1,1,false);""")
        step = f"""INSERT INTO plugin_operation_steps(conversation_id,plugin_id,revision,progress,reason)
                   VALUES ('{group}','probe',1,'SUCCEEDED',NULL);"""
        # An invalid audit must abort the enclosing transaction.
        self.assertIn('check constraint', self.psql(
            'BEGIN; UPDATE plugin_lifecycle SET pending=true;' + step.replace('SUCCEEDED', 'FAILED') + 'COMMIT;',
            success=False))
        self.assertEqual(self.psql("SELECT pending FROM plugin_lifecycle;"), 'f')
        self.psql(step.replace('SUCCEEDED', 'PREPARING') + step)
        self.assertIn('already completed', self.psql(step.replace('SUCCEEDED', 'CHECKING'), success=False))
        for table in ('plugin_operations', 'plugin_operation_steps'):
            for statement in (f'DELETE FROM {table};', f'UPDATE {table} SET revision=2;'):
                self.assertIn('immutable', self.psql(statement, success=False))

        def source():
            event = uuid.uuid4()
            self.psql(f"""BEGIN;
                SELECT 1 FROM conversations WHERE conversation_id='{group}' FOR UPDATE;
                INSERT INTO outbox_events(event_id,aggregate_type,aggregate_id,event_type,conversation_id,payload)
                    VALUES ('{event}','plugin','{group}','plugin.lifecycle','{group}','{{}}');
                INSERT INTO wasm_event_sources(event_id,conversation_id,actor_id) VALUES ('{event}','{group}','{actor}');
                COMMIT;""")
            return str(event)

        subscribe = f"""BEGIN;
            SELECT 1 FROM conversations WHERE conversation_id='{group}' FOR UPDATE;
            INSERT INTO plugin_subscriptions(conversation_id,plugin_id,event_type)
                VALUES ('{group}','probe','plugin.lifecycle');
            COMMIT;"""
        eligible = """SELECT event_id FROM wasm_event_sources JOIN plugin_subscriptions USING (conversation_id)
                      WHERE source_order > after_order;"""
        source()
        self.psql(subscribe)
        event = source()
        self.assertEqual(self.psql(eligible), event)
        self.assertIn('check constraint', self.psql(f"UPDATE plugin_lifecycle SET claim_event='{event}';", success=False))
        self.psql(f"""UPDATE plugin_lifecycle SET claim_event='{event}', claim_version='1', claim_revision=1;
                      UPDATE plugin_lifecycle SET pending=true;""")
        snapshot = """UPDATE plugin_lifecycle SET snapshot='{"version":"1","kv":{"key":null}}';"""
        self.assertIn('check constraint', self.psql(snapshot, success=False))
        self.psql("UPDATE plugin_lifecycle SET claim_event=NULL, claim_version=NULL, claim_revision=NULL;" + snapshot)
        self.assertEqual(self.psql("SELECT jsonb_typeof(snapshot->'kv'->'key') FROM plugin_lifecycle;"), 'null')
        self.assertIn('check constraint', self.psql('UPDATE plugin_lifecycle SET pending=false;', success=False))
        self.psql('DELETE FROM plugin_subscriptions;')
        source()
        self.psql(subscribe)
        self.assertEqual(self.psql(eligible), '')
        self.migrate('down', '--allow-data-loss')  # 0008
        self.assertIn('0007 rollback would discard', self.migrate('down', '--allow-data-loss', success=False))
        self.assertIn('0007_plugin_lifecycle: applied', self.migrate('status'))
        self.assertEqual(self.psql("SELECT pending,revision FROM plugin_lifecycle;"), 't|1')
        self.assertEqual(self.psql("SELECT count(*) FROM plugin_operation_steps;"), '2')

    def test_lifecycle_step_cannot_reopen_a_completed_operation_from_an_old_snapshot(self):
        self.seed_0001()
        self.group()
        self.migrate('up')
        group = '30000000-0000-4000-8000-000000000002'
        actor = '10000000-0000-4000-8000-000000000001'
        request = '40000000-0000-4000-8000-000000000006'
        lock = "SELECT plugin_id FROM plugin_instances WHERE plugin_id='probe' FOR UPDATE;"
        checking = f"""INSERT INTO plugin_operation_steps(conversation_id,plugin_id,revision,progress)
                       VALUES ('{group}','probe',1,'CHECKING');"""
        self.psql(f"""BEGIN;
            INSERT INTO plugin_instances(conversation_id,plugin_id,status)
                VALUES ('{group}','probe','INSTALLING');
            INSERT INTO plugin_operations(actor_id,conversation_id,request_id,plugin_id,revision,command)
                VALUES ('{actor}','{group}','{request}','probe',1,
                    '{{"requestId":"{request}","pluginId":"probe","expectedRevision":0,"operation":"INSTALL",
                       "target":{{"version":"1","packageHash":"{'a'*64}","purpose":"TEST","permissions":[]}},
                       "confirmRetained":false}}');
            INSERT INTO plugin_lifecycle(conversation_id,plugin_id,revision,operation_revision,pending)
                VALUES ('{group}','probe',1,1,true);
            {checking}
            COMMIT;""")

        late = subprocess.Popen(['psql', '-X', '-v', 'ON_ERROR_STOP=1', '-qAt'],
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True, env=self.env)
        self.addCleanup(self.cleanup_process, late)
        late.stdin.write("BEGIN ISOLATION LEVEL REPEATABLE READ; SELECT progress FROM plugin_operation_steps;\n")
        late.stdin.flush()
        self.assertEqual(late.stdout.readline().strip(), 'CHECKING')

        # The other connection holds the instance lock but does not rewrite the
        # instance. Acquiring that lock later cannot refresh a fixed snapshot.
        self.assertEqual(self.psql(f"""BEGIN;
            {lock}
            UPDATE plugin_lifecycle SET pending=false;
            INSERT INTO plugin_operation_steps(conversation_id,plugin_id,revision,progress,reason)
                VALUES ('{group}','probe',1,'FAILED','health');
            COMMIT;"""), 'probe')
        output, error = late.communicate(lock + checking + "COMMIT;\n", timeout=10)
        self.assertEqual(output.strip(), 'probe', error)
        self.assertEqual(late.returncode, 3, error)
        self.assertIn('fixed snapshot', error)
        self.assertIn('fixed snapshot', self.psql(
            'BEGIN ISOLATION LEVEL SERIALIZABLE;' + lock + checking, success=False))
        self.assertIn('already completed', self.psql(
            'BEGIN ISOLATION LEVEL READ COMMITTED;' + lock + checking, success=False))
        self.assertEqual(self.psql("SELECT pending FROM plugin_lifecycle; "
                                   "SELECT progress FROM plugin_operation_steps ORDER BY step_id;"),
                         'f\nCHECKING\nFAILED')

    def test_presentation_upgrade_keeps_0005_and_pins_the_selected_version(self):
        self.seed_0001()
        self.group()
        self.migrate('up')
        self.migrate('down', '--allow-data-loss')  # 0008
        self.migrate('down', '--allow-data-loss')  # 0007
        self.migrate('down', '--allow-data-loss')
        self.assertIn('0006_group_presentation: pending', self.migrate('status'))
        sample = json.loads((ROOT / 'contracts/fixtures/registry/surface-v2.1.json').read_text(encoding='utf8'))['positive'][0]
        fixture = json.loads((ROOT / 'contracts/fixtures/group/presentation.json').read_text(encoding='utf8'))
        manifest = sample['request']['package']['manifest']
        group = fixture['conversationId']
        plugin, version = manifest['pluginId'], manifest['version']
        owner = '10000000-0000-4000-8000-000000000001'
        request = '40000000-0000-4000-8000-000000000008'
        key = "decode('" + manifest['signerKey'] + "','base64')"
        self.psql(f"""
            INSERT INTO registry_keys(public_key) VALUES ({key});
            INSERT INTO registry_publishers VALUES ('{plugin}', '{owner}', {key}, true);
            INSERT INTO plugin_artifacts(plugin_id, version, package_hash, renderer_hash, manifest, status,
                                         registry_format, execution_type, publisher_id, signer_key, validator_version)
            VALUES ('{plugin}', '{version}', '{sample['request']['packageHash']}', '{sample['receipt']['rendererHash']}',
                    '{json.dumps(manifest)}', 'VERIFIED', '2.1', 'DECLARATIVE_UI', '{owner}', {key}, 'registry-2.1.0');
            INSERT INTO plugin_instances(conversation_id, plugin_id, active_version, status, grants)
            VALUES ('{group}', '{plugin}', '{version}', 'ENABLED', '{json.dumps(fixture['grant'])}');
        """)
        history = """SELECT to_jsonb(a) FROM plugin_artifacts a;
                     SELECT to_jsonb(i) FROM plugin_instances i;
                     SELECT to_jsonb(m) FROM schema_migrations m WHERE version < '0006' ORDER BY version;"""
        before = self.psql(history)
        self.migrate('up')
        self.assertEqual(self.psql(history), before)
        self.assertEqual(self.psql('SELECT count(*) FROM group_presentations;'), '0')
        self.migrate('down', '--allow-data-loss')  # 0008
        self.migrate('down', '--allow-data-loss')  # 0007
        self.migrate('down', '--allow-data-loss')
        self.assertEqual(self.psql(history), before)
        self.migrate('up')
        select = f"INSERT INTO group_presentations VALUES ('{group}', 1, '{plugin}', '{version}', 'TEST');"
        receipt = f"INSERT INTO group_presentation_receipts VALUES ('{owner}','{group}','{request}',0,'{plugin}','{version}',1);"
        self.assertIn('foreign key', self.psql(select.replace(f"'{version}'", 'NULL'), success=False))
        self.assertIn('foreign key', self.psql(select.replace(version, '9.9.9'), success=False))
        self.assertIn('check constraint', self.psql(select.replace("'TEST'", 'NULL'), success=False))
        self.assertIn('check constraint', self.psql(receipt.replace(',1);', ',2);'), success=False))
        self.psql(select)
        self.assertIn('duplicate key', self.psql(select, success=False))
        self.migrate('down', '--allow-data-loss')  # 0008
        self.migrate('down', '--allow-data-loss')  # 0007
        self.assertIn('0006 rollback would discard', self.migrate('down', '--allow-data-loss', success=False))
        self.psql(receipt)
        self.assertIn('duplicate key', self.psql(receipt, success=False))
        self.assertIn('immutable', self.psql('UPDATE group_presentation_receipts SET revision=0;', success=False))
        self.assertIn('immutable', self.psql('DELETE FROM group_presentation_receipts;', success=False))
        self.psql("UPDATE plugin_instances SET status='DISABLED', active_version=NULL;")
        self.assertEqual(self.psql("SELECT version, purpose FROM group_presentations;"), f"{version}|TEST")
        self.psql("UPDATE group_presentations SET revision=2, plugin_id=NULL, version=NULL, purpose=NULL;")
        self.assertEqual(self.psql('SELECT revision FROM group_presentations;'), '2')
        self.assertEqual(self.psql('SELECT version, revision FROM group_presentation_receipts;'), f"{version}|1")

    def test_presentation_initial_noop_receipt_alone_prevents_rollback(self):
        self.seed_0001()
        self.group()
        self.migrate('up')
        self.psql("""INSERT INTO group_presentation_receipts(actor_id,conversation_id,request_id,expected_revision,revision)
                     SELECT created_by,conversation_id,group_create_request_id,0,0 FROM conversations WHERE kind='GROUP';""")
        self.assertEqual(self.psql('SELECT count(*) FROM group_presentations;'), '0')
        self.migrate('down', '--allow-data-loss')  # 0008
        self.migrate('down', '--allow-data-loss')  # 0007
        self.assertIn('0006 rollback would discard', self.migrate('down', '--allow-data-loss', success=False))
        self.assertIn('0006_group_presentation: applied', self.migrate('status'))
        self.assertEqual(self.psql('SELECT count(*) FROM group_presentation_receipts;'), '1')

    def test_checksums_and_unknown_or_gapped_ledger_fail_closed(self):
        digest=self.seed_0001()
        self.psql("UPDATE schema_migrations SET checksum='wrong';")
        self.assertIn('checksum',self.migrate('up',success=False))
        self.assertIn('checksum',self.migrate('status',success=False))
        self.assertIn('checksum',self.migrate('down','--allow-data-loss',success=False))
        self.assertEqual(self.psql("SELECT to_regclass('group_operation_receipts') IS NULL;"),'t')
        self.psql(f"UPDATE schema_migrations SET checksum='{digest}'; INSERT INTO schema_migrations(version,checksum) VALUES('9999_unknown','wrong');")
        self.assertIn('known ordered prefix',self.migrate('up',success=False))


    def test_single_physical_ledger_record_cannot_alias_canonical_rows(self):
        import hashlib
        digest1 = self.seed_0001()
        digest2 = hashlib.sha256((UP.parent / '0002_group_operations.up.sql').read_text(encoding='utf8').encode('utf8')).hexdigest()
        cases = (
            ('version', '0001_initial\t' + digest1 + '\n0002_group_operations', digest2),
            ('checksum', '0001_initial', digest1 + '\n0002_group_operations\t' + digest2),
        )
        for field, version, digest in cases:
            self.psql(f"UPDATE schema_migrations SET version='{version}',checksum='{digest}';")
            before = self.psql('SELECT json_agg(json_build_array(version,checksum,applied_at) ORDER BY version) FROM schema_migrations;')
            self.assertEqual(self.psql('SELECT count(*) FROM schema_migrations;'), '1')
            for arguments in (('status',), ('up',), ('down', '--allow-data-loss')):
                with self.subTest(field=field, arguments=arguments):
                    self.migrate(*arguments, success=False)
                    self.assertEqual(self.psql('SELECT json_agg(json_build_array(version,checksum,applied_at) ORDER BY version) FROM schema_migrations;'), before)
                    self.assertEqual(self.psql("SELECT to_regclass('group_operation_receipts') IS NULL;"), 't')
                    self.assertEqual(self.psql('SELECT text_body FROM messages;'), 'old fixture')

    def test_failure_in_0002_rolls_back_whole_pending_batch(self):
        self.psql('CREATE TABLE group_operation_receipts(preexisting int);')
        self.assertIn('already exists',self.migrate('up',success=False))
        self.assertEqual(self.psql("SELECT to_regclass('users') IS NULL AND to_regclass('schema_migrations') IS NULL AND to_regprocedure('group_operation_ids_canonical(uuid[])') IS NULL;"),'t')
        self.assertEqual(self.psql('SELECT count(*) FROM group_operation_receipts;'),'0')

    def test_receipts_keep_original_result_and_enforce_identity_and_targets(self):
        self.seed_0001();self.migrate('up');self.group()
        self.psql(self.receipt())
        original=self.psql('SELECT target_user_ids,added_member_user_ids,created_at FROM group_operation_receipts;')
        self.psql("INSERT INTO conversation_members(conversation_id,user_id,role) VALUES('30000000-0000-4000-8000-000000000002','10000000-0000-4000-8000-000000000003','MEMBER');")
        self.assertEqual(self.psql('SELECT target_user_ids,added_member_user_ids,created_at FROM group_operation_receipts;'),original)
        self.assertIn('duplicate key',self.psql(self.receipt(),success=False))
        self.psql(self.receipt('ADD',added="ARRAY[]::uuid[]"))
        self.assertEqual(self.psql('SELECT count(*) FROM group_operation_receipts;'),'2')
        self.psql("INSERT INTO conversations(conversation_id,kind,created_by,group_create_request_id) VALUES('30000000-0000-4000-8000-000000000003','GROUP','10000000-0000-4000-8000-000000000001','40000000-0000-4000-8000-000000000003');")
        self.assertIn('group_create_receipt_identity',self.psql(self.receipt(conversation='30000000-0000-4000-8000-000000000003'),success=False))
        self.psql(self.receipt('ADD',conversation='30000000-0000-4000-8000-000000000003',added="ARRAY[]::uuid[]"))

        for sql in [
            self.receipt('ADD',request='40000000-0000-4000-8000-000000000003',targets="ARRAY[]::uuid[]",added="ARRAY[]::uuid[]"),
            self.receipt('ADD',request='40000000-0000-4000-8000-000000000003',targets="ARRAY['10000000-0000-4000-8000-000000000002','10000000-0000-4000-8000-000000000002']::uuid[]",added="ARRAY[]::uuid[]"),
            self.receipt('ADD',request='40000000-0000-4000-8000-000000000003',targets="ARRAY['10000000-0000-4000-8000-000000000003','10000000-0000-4000-8000-000000000002']::uuid[]",added="ARRAY[]::uuid[]"),
            self.receipt('ADD',request='40000000-0000-4000-8000-000000000003',targets="ARRAY[NULL]::uuid[]",added="ARRAY[]::uuid[]"),
            self.receipt('ADD',request='40000000-0000-4000-8000-000000000003',targets="ARRAY['10000000-0000-4000-8000-000000000001']::uuid[]",added="ARRAY[]::uuid[]"),
            self.receipt('CREATE',request='40000000-0000-4000-8000-000000000003',added="ARRAY['10000000-0000-4000-8000-000000000002']::uuid[]"),
            self.receipt('ADD',request='40000000-0000-4000-8000-000000000003',added="ARRAY['10000000-0000-4000-8000-000000000003']::uuid[]"),
        ]:
            with self.subTest(sql=sql):self.assertIn('check constraint',self.psql(sql,success=False))
        self.assertEqual(self.psql('SELECT count(*) FROM group_operation_receipts;'),'3')

    def test_receipt_rollback_keeps_business_state_and_allows_reentry(self):
        self.seed_0001();self.migrate('up');self.group();self.psql(self.receipt())
        self.migrate('down', '--allow-data-loss')  # 0008
        self.migrate('down', '--allow-data-loss')  # 0007
        self.migrate('down', '--allow-data-loss')  # 0006 has no group presentations or receipts
        self.migrate('down', '--allow-data-loss')  # 0005 has no 2.1 artifacts
        self.migrate('down', '--allow-data-loss')  # 0004 has no WASM history
        self.migrate('down','--allow-data-loss')
        self.migrate('down','--allow-data-loss')
        self.assertEqual(self.psql("SELECT count(*) FROM conversations WHERE kind='GROUP';"),'1')
        self.assertEqual(self.psql("SELECT count(*) FROM messages;"),'1')
        self.assertEqual(self.psql('SELECT count(*) FROM schema_migrations;'),'1')
        self.migrate('up')
        self.assertEqual(self.psql('SELECT count(*) FROM group_operation_receipts;'),'0')


    def seed_wasm_instance(self):
        self.seed_0001()
        self.migrate('up')
        self.migrate('down', '--allow-data-loss')  # 0008
        self.migrate('down', '--allow-data-loss')  # 0007
        self.migrate('down', '--allow-data-loss')
        self.migrate('down', '--allow-data-loss')
        self.migrate('down', '--allow-data-loss')  # 0004
        # A populated 0003 database containing a legacy IM event and an instance.
        self.psql("""
            INSERT INTO plugin_artifacts(plugin_id,version,package_hash,backend_hash,renderer_hash,manifest,status)
            VALUES ('echo','1','p','b','r','{}','VERIFIED');
            INSERT INTO plugin_instances(conversation_id,plugin_id,active_version,status)
            SELECT conversation_id,'echo','1','ENABLED' FROM conversations;
        """)
        self.migrate('up')
        self.assertEqual(self.psql('SELECT consecutive_violations FROM plugin_instances;'), '0')
        self.assertEqual(self.psql('SELECT count(*) FROM wasm_event_sources;'), '0')
        self.assertEqual(self.psql('SELECT text_body FROM messages;'), 'old fixture')

    def wasm_message_event(self, seq, sender='alice'):
        event, message, request = (uuid.uuid4() for _ in range(3))
        self.psql(f"""
            BEGIN;
            INSERT INTO messages(server_message_id,conversation_id,sender_id,request_id,seq,kind,text_body)
            SELECT '{message}',conversation_id,user_id,'{request}',{seq},'TEXT','event input'
            FROM conversations CROSS JOIN users WHERE username='{sender}';
            INSERT INTO outbox_events(event_id,aggregate_type,aggregate_id,event_type,conversation_id,message_id,payload)
            SELECT '{event}','message',server_message_id,'message.created',conversation_id,server_message_id,'{{}}'
            FROM messages WHERE server_message_id='{message}';
            INSERT INTO wasm_event_sources(event_id,conversation_id,actor_id)
            SELECT '{event}',conversation_id,sender_id FROM messages WHERE server_message_id='{message}';
            COMMIT;
        """)
        return event

    def test_wasm_action_receipt_identity_audit_and_rollback(self):
        self.seed_wasm_instance()
        # The historical event has Alice's sender identity, even though 0003
        # recorded no dispatch authority. Bob cannot acquire it by attribution.
        self.assertIn('differs from message sender', self.psql("""INSERT INTO wasm_event_sources
            SELECT event_id,conversation_id,user_id FROM outbox_events CROSS JOIN users
            WHERE username='bob';""", success=False))
        first = self.wasm_message_event(2)
        second = self.wasm_message_event(3, sender='bob')
        request = uuid.uuid4()
        receipt = f"""INSERT INTO wasm_action_receipts(conversation_id,plugin_id,request_id,version,event_id,action,arguments)
            SELECT conversation_id,'echo','{request}','1',event_id,'plugin_state','{{"op":"put","key":"x","value":1}}'
            FROM wasm_event_sources WHERE event_id='{first}';"""

        def attempt(event, outcome):
            return f"""INSERT INTO wasm_action_attempts(conversation_id,plugin_id,version,event_id,request_id,action,outcome)
                SELECT conversation_id,'echo','1',event_id,'{request}','plugin_state','{outcome}'
                FROM wasm_event_sources WHERE event_id='{event}';"""

        effect = """INSERT INTO plugin_kv(conversation_id,plugin_id,key,value,schema_version)
            SELECT conversation_id,'echo','x','1',1 FROM conversations;"""
        # Audit failure rolls back both the receipt and business effect.
        self.assertIn('check constraint', self.psql(
            'BEGIN;' + effect + receipt + attempt(first, 'invalid-outcome') + 'COMMIT;', success=False))
        for table in ('wasm_action_receipts', 'plugin_kv', 'wasm_action_attempts'):
            self.assertEqual(self.psql(f'SELECT count(*) FROM {table};'), '0')
        self.psql('BEGIN;' + effect + receipt + attempt(first, 'committed') + 'COMMIT;')
        self.assertIn('duplicate key', self.psql(receipt.replace(str(first), str(second)), success=False))
        self.group()
        self.psql("""INSERT INTO plugin_instances(conversation_id,plugin_id,active_version,status)
            SELECT conversation_id,'echo','1','ENABLED' FROM conversations WHERE kind='GROUP';""")
        other_space = self.psql("SELECT conversation_id FROM conversations WHERE kind='GROUP';")
        self.assertIn('foreign key constraint', self.psql(
            receipt.replace("SELECT conversation_id,", f"SELECT '{other_space}',"), success=False))
        other_plugin = "INSERT INTO plugin_artifacts(plugin_id,version,package_hash,backend_hash,renderer_hash,manifest,status) VALUES ('poll','1','q','c','s','{}','VERIFIED');"
        self.psql(other_plugin + """INSERT INTO plugin_instances(conversation_id,plugin_id,active_version,status)
            SELECT conversation_id,'poll','1','ENABLED' FROM conversations WHERE kind='DIRECT';""")
        # A second plugin can use the same guest request ID within this space.
        self.psql('BEGIN;' + receipt.replace("'echo'", "'poll'") + attempt(first, 'committed').replace("'echo'", "'poll'") + 'ROLLBACK;')
        self.psql(attempt(first, 'replayed') + attempt(first, 'denied') + attempt(second, 'conflict'))
        self.assertEqual(self.psql("""SELECT u.username,a.plugin_id,a.version,a.action,a.outcome
            FROM wasm_action_attempts a JOIN wasm_event_sources s USING (event_id,conversation_id)
            JOIN users u ON u.user_id=s.actor_id ORDER BY attempt_id;""").splitlines(),
            ['alice|echo|1|plugin_state|committed', 'alice|echo|1|plugin_state|replayed',
             'alice|echo|1|plugin_state|denied', 'bob|echo|1|plugin_state|conflict'])
        self.assertEqual(self.psql('SELECT value FROM plugin_kv;'), '1')
        self.assertIn('immutable', self.psql('UPDATE wasm_event_sources SET actor_id=actor_id;', success=False))
        self.assertIn('immutable', self.psql('DELETE FROM wasm_action_attempts;', success=False))
        self.migrate('down', '--allow-data-loss')  # 0008
        self.migrate('down', '--allow-data-loss')  # 0007
        self.migrate('down', '--allow-data-loss')  # 0006 has no group presentations or receipts
        self.migrate('down', '--allow-data-loss')  # 0005 has no 2.1 artifacts
        self.assertIn('rollback would discard', self.migrate('down', '--allow-data-loss', success=False))
        self.assertIn('0004_wasm_execution: applied', self.migrate('status'))
        self.assertEqual(self.psql('SELECT count(*) FROM wasm_action_receipts;'), '1')

    def test_wasm_action_argument_storage_domain(self):
        inputs_path = ROOT / 'contracts/fixtures/wasm-guest-v1/action-storage.json'
        inputs = json.loads(inputs_path.read_text(encoding='utf8'))['inputs']

        def literal(value):
            return "'" + value.replace("'", "''") + "'"

        for name, case in inputs.items():
            with self.subTest(input=name):
                raw = literal(case['argsJson'])
                # JSON syntax and jsonb storage are separate checks in PostgreSQL 16.
                self.assertEqual(self.psql(f"""SELECT pg_input_is_valid({raw}, 'json'),
                    coalesce((pg_input_error_info({raw}, 'jsonb')).sql_error_code, 'ok');"""),
                    't|' + case.get('sqlState', 'ok'))
                if 'storageAs' in case:
                    equivalent = literal(inputs[case['storageAs']]['argsJson'])
                    self.assertEqual(self.psql(f"SELECT jsonb_typeof({equivalent}::jsonb);"), 'object')

        text_error = self.psql(r"""\set VERBOSITY verbose
            SELECT convert_from(decode('610062', 'hex'), 'UTF8');""", success=False)
        self.assertIn('22021', text_error)
        self.seed_wasm_instance()
        event = self.wasm_message_event(2)
        request = uuid.uuid4()
        invalid = literal(inputs['nested-value-nul']['argsJson'])
        messages = self.psql('SELECT count(*) FROM messages;')
        # The committed event identifies the actor even when its attempted
        # arguments cannot themselves enter a jsonb column.
        attempt = f"""INSERT INTO wasm_action_attempts
            (conversation_id,plugin_id,version,event_id,request_id,action,outcome)
            SELECT conversation_id,'echo','1',event_id,'{request}','plugin_state','invalid'
            FROM wasm_event_sources WHERE event_id='{event}' AND
                (pg_input_error_info({invalid}, 'jsonb')).sql_error_code='22P05'
            RETURNING outcome;"""
        for _ in range(2):
            self.assertEqual(self.psql(attempt), 'invalid')
        self.assertEqual(self.psql(f"""SELECT count(*) FROM wasm_action_attempts
            WHERE event_id='{event}' AND request_id='{request}' AND outcome='invalid';"""), '2')
        self.assertEqual(self.psql('SELECT count(*) FROM messages;'), messages)
        for table in ('plugin_kv', 'wasm_action_receipts', 'wasm_execution_results'):
            self.assertEqual(self.psql(f'SELECT count(*) FROM {table};'), '0')
        self.assertEqual(self.psql('SELECT consecutive_violations FROM plugin_instances;'), '0')

    def test_wasm_duplicate_delivery_and_atomic_owner_notification(self):
        import time
        from concurrent.futures import ThreadPoolExecutor

        self.seed_wasm_instance()
        events = [self.wasm_message_event(seq) for seq in range(2, 7)]
        space = self.psql('SELECT conversation_id FROM conversations;')
        owner = self.psql("SELECT user_id FROM conversation_members WHERE role='OWNER' AND left_at IS NULL;")
        notification = uuid.uuid4()
        # Reference Core transaction for both profiles. Each connection operates on
        # real PostgreSQL constraints. Unknown host failures never enter this path.
        def record(event, outcome):
            return f"""DO $apply$
            DECLARE
                instance plugin_instances%ROWTYPE;
                prior wasm_execution_results%ROWTYPE;
                recipient uuid;
                new_cursor bigint;
                notice jsonb;
            BEGIN
                SELECT * INTO STRICT instance FROM plugin_instances
                    WHERE conversation_id='{space}' AND plugin_id='echo' FOR UPDATE;
                SELECT * INTO prior FROM wasm_execution_results
                    WHERE conversation_id='{space}' AND plugin_id='echo' AND event_id='{event}';
                IF FOUND THEN
                    IF prior.version <> '1' OR prior.outcome <> '{outcome}' THEN
                        RAISE EXCEPTION 'conflicting execution result';
                    END IF;
                    RETURN;
                END IF;
                IF instance.status <> 'ENABLED' OR instance.active_version IS DISTINCT FROM '1' THEN
                    RAISE EXCEPTION 'instance unavailable';
                END IF;
                INSERT INTO wasm_execution_results VALUES ('{space}','echo','1','{event}','{outcome}');
                UPDATE plugin_instances SET consecutive_violations =
                    CASE WHEN '{outcome}'='success' THEN 0 ELSE consecutive_violations+1 END
                    WHERE conversation_id='{space}' AND plugin_id='echo'
                    RETURNING consecutive_violations INTO instance.consecutive_violations;
                IF instance.consecutive_violations = 3 THEN
                    UPDATE plugin_instances SET status='AUTO_DISABLED' WHERE conversation_id='{space}' AND plugin_id='echo';
                    SELECT user_id INTO STRICT recipient FROM conversation_members
                        WHERE conversation_id='{space}' AND role='OWNER' AND left_at IS NULL;
                    INSERT INTO user_sync_events(user_id,event_type,payload) VALUES (recipient,'plugin.changed','{{}}')
                        RETURNING cursor_id INTO new_cursor;
                    notice := jsonb_build_object('eventId','{notification}','cursor',new_cursor::text,
                        'kind','plugin.changed','subjectId','{space}','revision',new_cursor);
                    UPDATE user_sync_events SET payload=notice WHERE user_id=recipient AND cursor_id=new_cursor;
                    INSERT INTO outbox_events(event_id,aggregate_type,aggregate_id,event_type,payload)
                        VALUES ('{notification}','user',recipient,'plugin.changed',
                                jsonb_build_object('userId',recipient,'event',notice));
                END IF;
            END $apply$;"""

        state = 'SELECT status,consecutive_violations FROM plugin_instances;'
        for event, outcome, count in zip(events, ('timeout','success','limit','panic'), (1,0,1,2)):
            self.psql(record(event, outcome))
            self.assertEqual(self.psql(state), f'ENABLED|{count}')
        final = record(events[-1], 'timeout')
        self.psql("ALTER TABLE outbox_events ADD CONSTRAINT fail_notification CHECK (event_type <> 'plugin.changed');")
        self.assertIn('check constraint', self.psql(final, success=False))
        self.assertEqual(self.psql(state), 'ENABLED|2')
        self.assertEqual(self.psql('SELECT count(*) FROM wasm_execution_results;'), '4')
        self.assertEqual(self.psql("SELECT count(*) FROM user_sync_events WHERE event_type='plugin.changed';"), '0')
        self.psql('ALTER TABLE outbox_events DROP CONSTRAINT fail_notification;')

        # Hold the instance lock until both independent connections have actually
        # queued for it. Both process the same third violation.
        locker = subprocess.Popen(['psql','-X','-v','ON_ERROR_STOP=1','-qAt'],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=self.env)
        self.addCleanup(self.cleanup_process, locker)
        locker.stdin.write("BEGIN; SELECT 'locked' FROM plugin_instances FOR UPDATE;\n")
        locker.stdin.flush()
        self.assertEqual(locker.stdout.readline().strip(), 'locked')
        names = [f'{self.schema}_a', f'{self.schema}_b']
        with ThreadPoolExecutor(max_workers=2) as pool:
            calls = [pool.submit(self.psql, final, {**self.env, 'PGAPPNAME': name}) for name in names]
            try:
                until = time.monotonic() + 15
                waiting = f"""SELECT count(*) FROM pg_stat_activity WHERE application_name IN ('{names[0]}','{names[1]}')
                    AND cardinality(pg_blocking_pids(pid)) > 0;"""
                while self.psql(waiting) != '2':
                    self.assertLess(time.monotonic(), until, 'expected both deliveries to wait for the instance')
                    time.sleep(0.05)
            finally:
                locker.stdin.write('COMMIT;\n')
                locker.stdin.close()
            for call in calls:
                call.result(timeout=15)
        self.assertEqual(self.psql(state), 'AUTO_DISABLED|3')
        self.assertEqual(self.psql('SELECT count(*) FROM wasm_execution_results;'), '5')
        self.assertIn('conflicting execution result', self.psql(record(events[-1], 'success'), success=False))
        self.assertEqual(self.psql(f"""SELECT s.user_id,o.aggregate_id,s.payload=o.payload->'event'
            FROM user_sync_events s JOIN outbox_events o ON o.event_id=(s.payload->>'eventId')::uuid
            WHERE o.event_id='{notification}';"""), f'{owner}|{owner}|t')

    @staticmethod
    def cleanup_process(process):
        if process.poll() is None:process.kill()
        process.wait(timeout=10)
        for stream in (process.stdin,process.stdout,process.stderr):
            if stream is not None and not stream.closed:stream.close()

    def test_lock_serializes_concurrent_runners_and_stale_state_fails_without_effects(self):
        import time
        self.psql('CREATE TABLE schema_migrations(version text PRIMARY KEY,checksum text NOT NULL,applied_at timestamptz NOT NULL DEFAULT now());')
        lock=subprocess.Popen(['psql','-X','-v','ON_ERROR_STOP=1','-q','-A','-t'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,env=self.env)
        self.addCleanup(self.cleanup_process,lock)
        lock.stdin.write("BEGIN; SELECT pg_advisory_xact_lock(481233001); SELECT 'lock-held';\n");lock.stdin.flush()
        while True:
            line=lock.stdout.readline()
            self.assertTrue(line,'lock holder terminated unexpectedly')
            if line.strip()=='lock-held':break
        runners=[subprocess.Popen([sys.executable,str(RUNNER),'up'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,env=self.env) for _ in range(2)]
        for process in runners:self.addCleanup(self.cleanup_process,process)
        deadline=time.monotonic()+10
        waiting=0
        while waiting<2 and time.monotonic()<deadline:
            waiting=int(self.psql("SELECT count(*) FROM pg_locks WHERE locktype='advisory' AND objid=481233001 AND NOT granted;"))
            if waiting<2:time.sleep(0.05)
        self.assertEqual(waiting,2,'both real runners must wait on the same transaction advisory lock')
        lock.stdin.write('COMMIT;\n');lock.stdin.close();lock.wait(timeout=10)
        results=[(process.communicate(timeout=20),process.returncode) for process in runners]
        self.assertEqual(sorted(code for _,code in results),[0,1])
        self.assertIn('migration state changed concurrently',''.join(stderr for (_,stderr),_ in results))
        self.assertEqual(self.psql('SELECT count(*) FROM schema_migrations;'),'8')
        self.assertIn('already applied',self.migrate('up'))


if __name__ == "__main__":
    unittest.main()
