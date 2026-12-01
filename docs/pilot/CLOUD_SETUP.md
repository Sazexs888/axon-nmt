# Хмарний облік пілоту (Supabase)

Мета: відповіді учасників пілоту автоматично потрапляють у закриту базу під анонімним кодом P01–P99; дослідник вивантажує їх і запускає той самий аналіз, що й для файлів.

## 1. Створення бази (один раз)

1. https://supabase.com → New project (регіон Central EU).
2. SQL Editor → New query → встав увесь файл `supabase/schema.sql` → Run.
   - Створюються таблиці `pilot_codes`, `pilot_sessions`, `pilot_attempts`, `pilot_events`, `pilot_surveys` і коди P01–P30.
   - Правила RLS: сайт (ключ anon) може лише **додавати** рядки й лише з виданим активним кодом; читати, змінювати чи видаляти через API не може ніхто, крім власника.
3. Project Settings → API: скопіюй **Project URL** і ключ **anon / publishable**.
4. Встав їх у `app/pilot_config.js` (поля `supabaseUrl`, `anonKey`), запусти `py scripts/build_sw_manifest.py` і опублікуй сайт.

Ключ `service_role` / secret **не вставляй у код і не надсилай нікому**.

## 2. Видача кодів

- Таблиця `pilot_codes`: колонка `note` — лише псевдонім («друг 3»), без справжніх імен.
- Щоб вимкнути код: `active = false`. Щоб додати ще: `insert into pilot_codes(code) values ('P31');`.
- Розсилай посилання `https://<сайт>/app/?pilot=1` і код (текст — `docs/pilot/FRIENDS_MESSAGE.md`).

## 3. Перегляд і аналіз

- Швидкий перегляд: Supabase → Table Editor.
- Повне вивантаження (на своєму комп’ютері):

```powershell
$env:SUPABASE_URL="https://xxxx.supabase.co"
$env:SUPABASE_SERVICE_KEY="<service_role key>"
py scripts/pilot_cloud_export.py --out-dir data/pilot/cloud
py scripts/analyze_pilot.py --input-dir data/pilot/cloud --out-dir docs/research/pilot-real
```

Результат: файли `vektor-pilot-P…json` (формат як в експорті із застосунку), `sus/sus.csv` і `sus/sus_summary.md` (середній бал SUS; орієнтир — 68).

## 4. Як працює клієнт

- `app/pilot_cloud.js`: черга в localStorage (`vektor-pilot-cloud-queue-v1`), надсилання пакетами по 50 через REST без SDK, повтор при відновленні мережі, щохвилини й при згортанні вкладки; дублікати (409) вважаються вже збереженими.
- Якщо `app/pilot_config.js` порожній — хмара вимкнена, застосунок працює як раніше (лише локально + експорт файлу).
- CSP дозволяє з’єднання лише з `https://*.supabase.co` (і API асистента).
