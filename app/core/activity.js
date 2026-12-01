// Calendar activity metrics (streak, minutes per weekday) in the learner's local timezone.

function localDateKey(date) {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;
}

// A task left open while the learner is away (lunch, a night, a forgotten tab) is not
// study time. Each answer or card counts for at most ten minutes towards the totals.
export const MAX_COUNTED_SECONDS = 600;

/** Seconds of one answer/card that count as study time: finite, positive, capped. */
export function countedSeconds(seconds) {
  const value = Number(seconds);
  return Number.isFinite(value) && value > 0 ? Math.min(value, MAX_COUNTED_SECONDS) : 0;
}

/** Calendar based activity metrics; timestamps are interpreted in the learner's local timezone. */
export function activitySummary(attempts, now = new Date(), activityEvents = []) {
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const weekStart = new Date(today);
  weekStart.setDate(weekStart.getDate() - ((weekStart.getDay() + 6) % 7));
  const weekSeconds = Array(7).fill(0);
  const activeDays = new Set();
  for (const attempt of [...(Array.isArray(attempts) ? attempts : []), ...(Array.isArray(activityEvents) ? activityEvents : [])]) {
    const timestamp = Number(attempt?.timestamp);
    if (!Number.isFinite(timestamp) || timestamp <= 0) continue;
    const date = new Date(timestamp);
    const day = new Date(date.getFullYear(), date.getMonth(), date.getDate());
    if (day > today) continue;
    activeDays.add(localDateKey(day));
    const offset = Math.round((day - weekStart) / 86400000);
    const seconds = countedSeconds(attempt?.seconds);
    if (offset >= 0 && offset < 7 && seconds > 0) {
      weekSeconds[offset] = Math.min(Number.MAX_SAFE_INTEGER, weekSeconds[offset] + seconds);
    }
  }
  let streak = 0;
  const latest = activeDays.has(localDateKey(today)) ? today : new Date(today);
  if (!activeDays.has(localDateKey(latest))) latest.setDate(latest.getDate() - 1);
  if (activeDays.has(localDateKey(latest))) {
    for (let cursor = new Date(latest); activeDays.has(localDateKey(cursor));) {
      streak++;
      cursor.setDate(cursor.getDate() - 1);
    }
  }
  const labels = weekSeconds.map((_, index) => {
    const date = new Date(weekStart);
    date.setDate(date.getDate() + index);
    return date.toLocaleDateString('uk-UA', {weekday: 'short'}).replace('.', '').toLocaleUpperCase('uk-UA');
  });
  const todayIndex = Math.round((today - weekStart) / 86400000);
  return {weekSeconds, labels, streak, todaySeconds: weekSeconds[todayIndex] || 0};
}
