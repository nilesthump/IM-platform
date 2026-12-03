\set ON_ERROR_STOP on
\connect postgres
SET client_encoding='UTF8';
SELECT current_database(),getdatabaseencoding();
BEGIN;
CREATE TEMP TABLE plugin_kv(conversation_id uuid,plugin_id text,key text,value jsonb,PRIMARY KEY (conversation_id,plugin_id,key));
INSERT INTO plugin_kv VALUES('00000000-0000-4000-8000-000000000001','exact','seed',to_jsonb(repeat('x',4194304-6-(7))));
INSERT INTO plugin_kv VALUES('00000000-0000-4000-8000-000000000001','over','seed',to_jsonb(repeat('x',4194304-6-(7))));
INSERT INTO plugin_kv VALUES('00000000-0000-4000-8000-000000000001','over','票','null'::jsonb);
INSERT INTO plugin_kv VALUES('00000000-0000-4000-8000-000000000001','even','seed',to_jsonb(repeat('x',4194304-6-(-3))));
INSERT INTO plugin_kv VALUES('00000000-0000-4000-8000-000000000001','even','票','null'::jsonb);
INSERT INTO plugin_kv VALUES('00000000-0000-4000-8000-000000000001','shrink','seed',to_jsonb(repeat('x',4194304-6-(-3))));
INSERT INTO plugin_kv VALUES('00000000-0000-4000-8000-000000000001','shrink','票','null'::jsonb);
ANALYZE plugin_kv;
CREATE TEMP TABLE calls(name text, expected bool, stmt text);
PREPARE go(uuid,text,text,jsonb) AS WITH input(conversation_id,plugin_id,key,value) AS (VALUES ($1::uuid,$2::text,$3::text,$4::jsonb)),
proposed AS (SELECT input.*, CASE WHEN getdatabaseencoding()='UTF8'
  THEN octet_length(key)::bigint + octet_length(value::text)
  ELSE octet_length(convert_to(key,'UTF8'))::bigint + octet_length(convert_to(value::text,'UTF8')) END AS bytes FROM input)
SELECT CASE WHEN p.bytes <= (SELECT CASE WHEN getdatabaseencoding()='UTF8'
  THEN octet_length(key)::bigint + octet_length(value::text)
  ELSE octet_length(convert_to(key,'UTF8'))::bigint + octet_length(convert_to(value::text,'UTF8')) END FROM plugin_kv k
         WHERE (k.conversation_id,k.plugin_id,k.key)=(p.conversation_id,p.plugin_id,p.key))
  THEN false
  ELSE p.bytes + (SELECT COALESCE(sum(CASE WHEN getdatabaseencoding()='UTF8'
  THEN octet_length(key)::bigint + octet_length(value::text)
  ELSE octet_length(convert_to(key,'UTF8'))::bigint + octet_length(convert_to(value::text,'UTF8')) END),0) FROM plugin_kv k
         WHERE (k.conversation_id,k.plugin_id)=(p.conversation_id,p.plugin_id) AND k.key<>p.key) > 4194304
  END FROM proposed p;
INSERT INTO calls VALUES('go/exact',false,$s$EXECUTE go('00000000-0000-4000-8000-000000000001','exact','票','null')$s$);
INSERT INTO calls VALUES('go/over',true,$s$EXECUTE go('00000000-0000-4000-8000-000000000001','over','票','"abc"')$s$);
INSERT INTO calls VALUES('go/even',false,$s$EXECUTE go('00000000-0000-4000-8000-000000000001','even','票','null')$s$);
INSERT INTO calls VALUES('go/shrink',false,$s$EXECUTE go('00000000-0000-4000-8000-000000000001','shrink','票','1')$s$);
PREPARE java(uuid,varchar,varchar,varchar) AS WITH input(conversation_id,plugin_id,key,value) AS (VALUES ($1::uuid,$2::text,$3::text,$4::jsonb)),
proposed AS (SELECT input.*, CASE WHEN getdatabaseencoding()='UTF8'
  THEN octet_length(key)::bigint + octet_length(value::text)
  ELSE octet_length(convert_to(key,'UTF8'))::bigint + octet_length(convert_to(value::text,'UTF8')) END
 AS bytes FROM input)
SELECT CASE WHEN p.bytes <= (SELECT CASE WHEN getdatabaseencoding()='UTF8'
  THEN octet_length(key)::bigint + octet_length(value::text)
  ELSE octet_length(convert_to(key,'UTF8'))::bigint + octet_length(convert_to(value::text,'UTF8')) END
 FROM plugin_kv k
         WHERE (k.conversation_id,k.plugin_id,k.key)=(p.conversation_id,p.plugin_id,p.key))
  THEN false
  ELSE p.bytes + (SELECT COALESCE(sum(CASE WHEN getdatabaseencoding()='UTF8'
  THEN octet_length(key)::bigint + octet_length(value::text)
  ELSE octet_length(convert_to(key,'UTF8'))::bigint + octet_length(convert_to(value::text,'UTF8')) END
),0) FROM plugin_kv k
         WHERE (k.conversation_id,k.plugin_id)=(p.conversation_id,p.plugin_id) AND k.key<>p.key) > 4194304
  END FROM proposed p
;
INSERT INTO calls VALUES('java/exact',false,$s$EXECUTE java('00000000-0000-4000-8000-000000000001','exact','票','null')$s$);
INSERT INTO calls VALUES('java/over',true,$s$EXECUTE java('00000000-0000-4000-8000-000000000001','over','票','"abc"')$s$);
INSERT INTO calls VALUES('java/even',false,$s$EXECUTE java('00000000-0000-4000-8000-000000000001','even','票','null')$s$);
INSERT INTO calls VALUES('java/shrink',false,$s$EXECUTE java('00000000-0000-4000-8000-000000000001','shrink','票','1')$s$);
CREATE TEMP TABLE timings(name text,ms numeric,agg_loops int);
DO $check$
DECLARE r record; actual bool; plan jsonb; i int; item jsonb; expected_loops int;
BEGIN
 FOR i IN 1..33 LOOP
  FOR r IN SELECT * FROM calls ORDER BY md5(name||i::text) LOOP
   EXECUTE r.stmt INTO STRICT actual;
   IF actual IS DISTINCT FROM r.expected THEN RAISE EXCEPTION '% expected %, got %',r.name,r.expected,actual; END IF;
   EXECUTE 'EXPLAIN (ANALYZE, BUFFERS, TIMING OFF, FORMAT JSON) '||r.stmt INTO plan;
   IF i>3 THEN
    item:=jsonb_path_query_first(plan,'strict $.** ? (@."Node Type" == "Aggregate")');
    expected_loops:=CASE WHEN r.name LIKE '%/even' OR r.name LIKE '%/shrink' THEN 0 ELSE 1 END;
    IF item IS NULL OR (item->>'Actual Loops')::int <> expected_loops THEN RAISE EXCEPTION 'unexpected aggregate execution in %: %',r.name,plan; END IF;
    INSERT INTO timings VALUES (r.name,(plan->0->>'Execution Time')::numeric,(item->>'Actual Loops')::int);
   END IF;
  END LOOP;
 END LOOP;
END $check$;
SELECT current_database(),c.name,c.expected,count(*),min(agg_loops),max(agg_loops),round(percentile_cont(.5) within group(order by ms)::numeric,3),round(percentile_cont(.95) within group(order by ms)::numeric,3),round(max(ms),3) FROM timings t JOIN calls c USING(name) GROUP BY c.name,c.expected ORDER BY c.name;
SELECT current_database(),name,array_agg(ms) FROM timings GROUP BY name ORDER BY name;
ROLLBACK;
\connect quota_latin1
SET client_encoding='UTF8';
SELECT current_database(),getdatabaseencoding();
BEGIN;
CREATE TEMP TABLE plugin_kv(conversation_id uuid,plugin_id text,key text,value jsonb,PRIMARY KEY (conversation_id,plugin_id,key));
INSERT INTO plugin_kv VALUES('00000000-0000-4000-8000-000000000001','key-over','seed',to_jsonb(repeat('x',4194304-6-(5))));
INSERT INTO plugin_kv VALUES('00000000-0000-4000-8000-000000000001','value-over','seed',to_jsonb(repeat('x',4194304-6-(4))));
INSERT INTO plugin_kv VALUES('00000000-0000-4000-8000-000000000001','exact','seed',to_jsonb(repeat('x',4194304-6-(6))));
INSERT INTO plugin_kv VALUES('00000000-0000-4000-8000-000000000001','even','seed',to_jsonb(repeat('x',4194304-6-(-3))));
INSERT INTO plugin_kv VALUES('00000000-0000-4000-8000-000000000001','even','é','null'::jsonb);
INSERT INTO plugin_kv VALUES('00000000-0000-4000-8000-000000000001','shrink','seed',to_jsonb(repeat('x',4194304-6-(-3))));
INSERT INTO plugin_kv VALUES('00000000-0000-4000-8000-000000000001','shrink','é','null'::jsonb);
ANALYZE plugin_kv;
CREATE TEMP TABLE calls(name text, expected bool, stmt text);
PREPARE go(uuid,text,text,jsonb) AS WITH input(conversation_id,plugin_id,key,value) AS (VALUES ($1::uuid,$2::text,$3::text,$4::jsonb)),
proposed AS (SELECT input.*, CASE WHEN getdatabaseencoding()='UTF8'
  THEN octet_length(key)::bigint + octet_length(value::text)
  ELSE octet_length(convert_to(key,'UTF8'))::bigint + octet_length(convert_to(value::text,'UTF8')) END AS bytes FROM input)
SELECT CASE WHEN p.bytes <= (SELECT CASE WHEN getdatabaseencoding()='UTF8'
  THEN octet_length(key)::bigint + octet_length(value::text)
  ELSE octet_length(convert_to(key,'UTF8'))::bigint + octet_length(convert_to(value::text,'UTF8')) END FROM plugin_kv k
         WHERE (k.conversation_id,k.plugin_id,k.key)=(p.conversation_id,p.plugin_id,p.key))
  THEN false
  ELSE p.bytes + (SELECT COALESCE(sum(CASE WHEN getdatabaseencoding()='UTF8'
  THEN octet_length(key)::bigint + octet_length(value::text)
  ELSE octet_length(convert_to(key,'UTF8'))::bigint + octet_length(convert_to(value::text,'UTF8')) END),0) FROM plugin_kv k
         WHERE (k.conversation_id,k.plugin_id)=(p.conversation_id,p.plugin_id) AND k.key<>p.key) > 4194304
  END FROM proposed p;
INSERT INTO calls VALUES('go/key-over',true,$s$EXECUTE go('00000000-0000-4000-8000-000000000001','key-over','é','null')$s$);
INSERT INTO calls VALUES('go/value-over',true,$s$EXECUTE go('00000000-0000-4000-8000-000000000001','value-over','a','"é"')$s$);
INSERT INTO calls VALUES('go/exact',false,$s$EXECUTE go('00000000-0000-4000-8000-000000000001','exact','é','null')$s$);
INSERT INTO calls VALUES('go/even',false,$s$EXECUTE go('00000000-0000-4000-8000-000000000001','even','é','null')$s$);
INSERT INTO calls VALUES('go/shrink',false,$s$EXECUTE go('00000000-0000-4000-8000-000000000001','shrink','é','1')$s$);
PREPARE java(uuid,varchar,varchar,varchar) AS WITH input(conversation_id,plugin_id,key,value) AS (VALUES ($1::uuid,$2::text,$3::text,$4::jsonb)),
proposed AS (SELECT input.*, CASE WHEN getdatabaseencoding()='UTF8'
  THEN octet_length(key)::bigint + octet_length(value::text)
  ELSE octet_length(convert_to(key,'UTF8'))::bigint + octet_length(convert_to(value::text,'UTF8')) END
 AS bytes FROM input)
SELECT CASE WHEN p.bytes <= (SELECT CASE WHEN getdatabaseencoding()='UTF8'
  THEN octet_length(key)::bigint + octet_length(value::text)
  ELSE octet_length(convert_to(key,'UTF8'))::bigint + octet_length(convert_to(value::text,'UTF8')) END
 FROM plugin_kv k
         WHERE (k.conversation_id,k.plugin_id,k.key)=(p.conversation_id,p.plugin_id,p.key))
  THEN false
  ELSE p.bytes + (SELECT COALESCE(sum(CASE WHEN getdatabaseencoding()='UTF8'
  THEN octet_length(key)::bigint + octet_length(value::text)
  ELSE octet_length(convert_to(key,'UTF8'))::bigint + octet_length(convert_to(value::text,'UTF8')) END
),0) FROM plugin_kv k
         WHERE (k.conversation_id,k.plugin_id)=(p.conversation_id,p.plugin_id) AND k.key<>p.key) > 4194304
  END FROM proposed p
;
INSERT INTO calls VALUES('java/key-over',true,$s$EXECUTE java('00000000-0000-4000-8000-000000000001','key-over','é','null')$s$);
INSERT INTO calls VALUES('java/value-over',true,$s$EXECUTE java('00000000-0000-4000-8000-000000000001','value-over','a','"é"')$s$);
INSERT INTO calls VALUES('java/exact',false,$s$EXECUTE java('00000000-0000-4000-8000-000000000001','exact','é','null')$s$);
INSERT INTO calls VALUES('java/even',false,$s$EXECUTE java('00000000-0000-4000-8000-000000000001','even','é','null')$s$);
INSERT INTO calls VALUES('java/shrink',false,$s$EXECUTE java('00000000-0000-4000-8000-000000000001','shrink','é','1')$s$);
CREATE TEMP TABLE timings(name text,ms numeric,agg_loops int);
DO $check$
DECLARE r record; actual bool; plan jsonb; i int; item jsonb; expected_loops int;
BEGIN
 FOR i IN 1..33 LOOP
  FOR r IN SELECT * FROM calls ORDER BY md5(name||i::text) LOOP
   EXECUTE r.stmt INTO STRICT actual;
   IF actual IS DISTINCT FROM r.expected THEN RAISE EXCEPTION '% expected %, got %',r.name,r.expected,actual; END IF;
   EXECUTE 'EXPLAIN (ANALYZE, BUFFERS, TIMING OFF, FORMAT JSON) '||r.stmt INTO plan;
   IF i>3 THEN
    item:=jsonb_path_query_first(plan,'strict $.** ? (@."Node Type" == "Aggregate")');
    expected_loops:=CASE WHEN r.name LIKE '%/even' OR r.name LIKE '%/shrink' THEN 0 ELSE 1 END;
    IF item IS NULL OR (item->>'Actual Loops')::int <> expected_loops THEN RAISE EXCEPTION 'unexpected aggregate execution in %: %',r.name,plan; END IF;
    INSERT INTO timings VALUES (r.name,(plan->0->>'Execution Time')::numeric,(item->>'Actual Loops')::int);
   END IF;
  END LOOP;
 END LOOP;
END $check$;
SELECT current_database(),c.name,c.expected,count(*),min(agg_loops),max(agg_loops),round(percentile_cont(.5) within group(order by ms)::numeric,3),round(percentile_cont(.95) within group(order by ms)::numeric,3),round(max(ms),3) FROM timings t JOIN calls c USING(name) GROUP BY c.name,c.expected ORDER BY c.name;
SELECT current_database(),name,array_agg(ms) FROM timings GROUP BY name ORDER BY name;
ROLLBACK;
