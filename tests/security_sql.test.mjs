// Static guards for the Supabase security fixes of 02.12.2026 (SECURITY_AUDIT.md: CRIT-1, HIGH-1, HIGH-2).
// There is no live Postgres in CI, so these tests pin the invariants in the SQL text itself.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const read = name => fs.readFileSync(new URL(`../supabase/${name}`, import.meta.url), 'utf8');
const body = (sql, fn) => {
  const match = new RegExp(`create (or replace )?function public\\.${fn}\\(`).exec(sql);
  const start = match ? match.index : -1;
  assert.ok(start >= 0, `${fn} is defined`);
  return sql.slice(start, sql.indexOf('$$;', sql.indexOf('$$', start) + 2));
};

test('CRIT-1: no published teacher key, keys are bcrypt hashes scoped to one class', () => {
  for (const file of fs.readdirSync(new URL('../supabase/', import.meta.url))) {
    if (file.endsWith('.sql')) assert.doesNotMatch(read(file), /axon-teacher-/, `${file} must not contain a default teacher key`);
  }
  const sql = read('telemetry.sql');
  assert.match(sql, /create table if not exists public\.teacher_keys/);
  assert.match(sql, /key_hash text not null check \(key_hash like '\$2%'\)/);
  assert.match(sql, /delete from public\.teacher_secrets;/);
  assert.match(sql, /alter table public\.teacher_keys enable row level security/);
  assert.match(sql, /revoke all on public\.teacher_keys from anon, authenticated, public/);
  const fn = body(sql, 'teacher_list_telemetry');
  assert.match(fn, /extensions\.crypt\(coalesce\(p_secret, ''\), k\.key_hash\)/);
  assert.match(fn, /'class_required'/);
  assert.match(fn, /where lower\(t\.class_code\) = lower\(v_class\)/);
  assert.doesNotMatch(fn, /v_class is null or/, 'an empty class must not return every class');
});

test('HIGH-1: failed teacher attempts are recorded, not rolled back by an exception, and counted per class and client', () => {
  const fn = body(read('telemetry.sql'), 'teacher_list_telemetry');
  assert.doesNotMatch(fn, /raise exception/, 'an exception would roll back the failed-attempt insert');
  const failInsert = fn.indexOf("insert into public.teacher_auth_attempts (success, class_code, client) values (false");
  assert.ok(failInsert > 0);
  assert.ok(fn.indexOf("'invalid_teacher_secret'", failInsert) > failInsert, 'status is returned after logging the failure');
  assert.match(fn, /lower\(a\.class_code\) = lower\(v_class\) and a\.client = v_client/);
});

test('HIGH-2: every anonymous write path is quota-limited', () => {
  const quota = read('quota.sql');
  for (const fn of ['client_ip', 'take_quota', 'ensure_table_below']) assert.match(quota, new RegExp(`function public\\.${fn}\\(`));
  assert.doesNotMatch(quota, /grant execute/i, 'quota helpers are not callable by anon');
  assert.match(body(read('telemetry.sql'), 'upsert_student_telemetry'), /take_quota\('telemetry_write'/);
  assert.match(body(read('telemetry.sql'), 'upsert_student_telemetry'), /take_quota\('telemetry_new_student'/);
  const vault = body(read('account_vault.sql'), 'vault_put');
  assert.match(vault, /take_quota\('vault_new'/);
  assert.match(vault, /ensure_table_below\('public\.account_vault'/);
  assert.match(vault, /take_quota\('vault_update'/);
  const schema = read('schema.sql');
  assert.match(schema, /perform public\.take_quota\('pilot_' \|\| tg_table_name/);
  for (const t of ['pilot_sessions', 'pilot_attempts', 'pilot_events', 'pilot_surveys']) assert.ok(schema.includes(`'${t}'`));
  assert.match(read('user_progress.sql'), /pg_column_size\(payload\) < 2000000/);
});

test('teacher page requires a class code and ignores status-only rows', () => {
  const js = fs.readFileSync(new URL('../app/teacher/teacher_cloud.js', import.meta.url), 'utf8');
  assert.match(js, /if \(!classCode\)/);
  assert.match(js, /filter\(row => row && row\.student_id\)/);
  assert.match(fs.readFileSync(new URL('../app/teacher.html', import.meta.url), 'utf8'), /id="teacher-cloud-class" required/);
});

test('MED-1/MED-3: telemetry rows are guarded by a write token, old overloads and stored names are removed', () => {
  const sql = read('telemetry.sql');
  const fn = body(sql, 'upsert_student_telemetry');
  assert.match(fn, /p_token text/);
  assert.match(fn, /raise exception 'telemetry_forbidden'/);
  assert.match(fn, /raise exception 'class_required'/);
  assert.doesNotMatch(fn, /p_display_name/);
  assert.match(sql, /where p\.proname = 'upsert_student_telemetry'/);
  assert.match(sql, /update public\.student_telemetry set display_name = ''/);
});

test('MED-4: issued P01–P99 codes keep working, random codes are accepted, the SQL no longer issues guessable ones', async () => {
  const {validPilotCode} = await import('../app/pilot.js');
  assert.equal(validPilotCode('P07'), true);
  assert.equal(validPilotCode('P3FA9C21B'), true);
  assert.equal(validPilotCode('P100'), false);
  assert.doesNotMatch(read('schema.sql'), /^insert into public\.pilot_codes/m);
  // The table's own check must accept the random codes the SQL comment tells the researcher to issue.
  const checks = read('schema.sql').match(/code ~ '([^']+)'/g) || [];
  assert.ok(checks.length >= 2);
  for (const c of checks) {
    const re = new RegExp(c.slice(c.indexOf("'") + 1, -1));
    assert.ok(re.test('P3FA9C21B') && re.test('P07') && !re.test('P100'), c);
  }
});

test('MED-6: Pages publishes only the build through GitHub Actions', () => {
  const wf = fs.readFileSync(new URL('../.github/workflows/pages.yml', import.meta.url), 'utf8');
  assert.match(wf, /scripts\/build_pages\.py --out dist\/pages/);
  assert.match(wf, /path: dist\/pages/);
  assert.equal(fs.existsSync(new URL('../.nojekyll', import.meta.url)), false);
});
