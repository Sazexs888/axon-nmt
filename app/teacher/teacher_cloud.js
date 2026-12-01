import {PILOT_CLOUD} from '../pilot_config.js';

const $ = id => document.getElementById(id);
let lastRows = [];
let teacherFails = 0;
let teacherLockedUntil = 0;

function csvCell(value) {
  const s = String(value ?? '').replace(/\r?\n/g, ' ');
  const safe = /^[=+\-@\t\r]/.test(s) ? `'${s}` : s;
  return `"${safe.replace(/"/g, '""')}"`;
}

function td(text) {
  const cell = document.createElement('td');
  cell.textContent = String(text ?? '');
  return cell;
}

function renderCloudTable(rows) {
  const tbody = $('teacher-cloud-tbody');
  const wrap = $('teacher-cloud-table-wrap');
  const exportBtn = $('teacher-cloud-csv');
  if (!tbody || !wrap) return;
  tbody.replaceChildren();
  lastRows = rows;
  if (exportBtn) exportBtn.disabled = rows.length === 0;
  wrap.hidden = rows.length === 0;

  for (const row of rows) {
    const s = row.summary || {};
    const subj = s.subjects || {};
    const fmtSubj = id => {
      const r = subj[id];
      return r && r.attempts ? `${r.correct}/${r.attempts}` : '0';
    };
    const vocab = s.vocab || {};
    const exam = s.lastExam
      ? `${s.lastExam.subjectId}: ${s.lastExam.score200 ?? 'не склав'} (${s.lastExam.raw}/${s.lastExam.total})`
      : '—';
    const updated = row.updated_at ? new Date(row.updated_at).toLocaleString('uk-UA') : '—';

    const tr = document.createElement('tr');
    tr.append(
      td(row.display_name || row.student_id),
      td(row.class_code || 'open'),
      td(s.attemptsTotal ?? 0),
      td(`${s.accuracyPct ?? 0}%`),
      td(`${fmtSubj('math')} / ${fmtSubj('ukrainian')} / ${fmtSubj('history')} / ${fmtSubj('english')}`),
      td(`${vocab.known ?? 0} / ${vocab.unknown ?? 0}`),
      td(exam),
      td(`${s.minutes ?? 0} хв`),
      td(updated),
    );
    tbody.appendChild(tr);
  }
}

async function fetchCloudStudents() {
  const statusEl = $('teacher-cloud-status');
  const waitLeft = teacherLockedUntil - Date.now();
  if (waitLeft > 0) {
    if (statusEl) statusEl.textContent = `Забагато невдалих спроб. Зачекай ${Math.ceil(waitLeft / 1000)} с.`;
    return;
  }
  const secret = $('teacher-cloud-secret')?.value || '';
  const classCode = $('teacher-cloud-class')?.value.trim() || null;
  const url = String(PILOT_CLOUD?.supabaseUrl || '').replace(/\/$/, '');
  const key = String(PILOT_CLOUD?.anonKey || '');
  if (!url || !key) {
    if (statusEl) statusEl.textContent = 'Хмарний сервер Supabase не налаштований у pilot_config.js.';
    return;
  }
  if (!secret) {
    if (statusEl) statusEl.textContent = 'Введи секретний ключ учителя.';
    return;
  }
  if (statusEl) statusEl.textContent = 'Завантаження даних із сервера…';

  try {
    const res = await fetch(`${url}/rest/v1/rpc/teacher_list_telemetry`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        apikey: key,
        Authorization: `Bearer ${key}`,
      },
      body: JSON.stringify({p_secret: secret, p_class_code: classCode}),
    });
    if (!res.ok) {
      const msg = await res.text();
      if (msg.includes('rate_limited')) {
        teacherLockedUntil = Date.now() + 300000;
        if (statusEl) statusEl.textContent = 'Сервер тимчасово заблокував спроби через часті помилки (пауза 5 хв).';
      } else if (msg.includes('invalid_teacher_secret')) {
        teacherFails++;
        const steps = [0, 2000, 5000, 15000, 30000, 60000];
        const delay = steps[Math.min(steps.length - 1, teacherFails)];
        teacherLockedUntil = Date.now() + delay;
        if (statusEl) statusEl.textContent = `Невірний секретний ключ учителя. Пауза ${Math.round(delay / 1000)} с.`;
      } else if (statusEl) {
        statusEl.textContent = `Помилка сервера (${res.status}). Перевір, чи запущено supabase/telemetry.sql.`;
      }
      return;
    }
    teacherFails = 0;
    teacherLockedUntil = 0;
    const rows = await res.json();
    renderCloudTable(Array.isArray(rows) ? rows : []);
    if (statusEl) statusEl.textContent = `Завантажено учнів: ${rows.length}.`;
  } catch {
    if (statusEl) statusEl.textContent = 'Не вдалося з’єднатися з сервером (перевір інтернет).';
  }
}

function downloadCloudCsv() {
  if (!lastRows.length) return;
  const header = ['ID', 'Імʼя', 'Клас', 'Спроби', 'Точність %', 'Математика', 'Українська', 'Історія', 'Англійська', 'Словник Знаю', 'Словник Не знаю', 'Останній НМТ', 'Хвилини', 'Оновлено'];
  const lines = [header.map(csvCell).join(',')];
  for (const row of lastRows) {
    const s = row.summary || {};
    const subj = s.subjects || {};
    const f = id => (subj[id]?.attempts ? `${subj[id].correct}/${subj[id].attempts}` : '0');
    const exam = s.lastExam ? `${s.lastExam.subjectId} ${s.lastExam.score200 ?? 'не склав'} (${s.lastExam.raw}/${s.lastExam.total})` : '';
    lines.push([
      row.student_id, row.display_name || '', row.class_code || 'open',
      s.attemptsTotal ?? 0, s.accuracyPct ?? 0,
      f('math'), f('ukrainian'), f('history'), f('english'),
      s.vocab?.known ?? 0, s.vocab?.unknown ?? 0,
      exam, s.minutes ?? 0, row.updated_at || '',
    ].map(csvCell).join(','));
  }
  const blob = new Blob(['\uFEFF' + lines.join('\r\n')], {type: 'text/csv;charset=utf-8'});
  const link = document.createElement('a');
  link.href = URL.createObjectURL(blob);
  link.download = `axon-class-${new Date().toISOString().slice(0, 10)}.csv`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

$('teacher-cloud-load')?.addEventListener('click', fetchCloudStudents);
$('teacher-cloud-csv')?.addEventListener('click', downloadCloudCsv);
