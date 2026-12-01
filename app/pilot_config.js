/**
 * Хмарний облік пілоту (Supabase). Порожні значення = хмару вимкнено,
 * застосунок працює як раніше: дані лише на пристрої + експорт файлу.
 * anonKey — публічний ключ (anon / publishable); захист дають правила RLS у supabase/schema.sql.
 * НІКОЛИ не вставляй сюди service_role / secret ключ.
 */
export const PILOT_CLOUD = {
  supabaseUrl: 'https://pljvqefqwiqkhwtcwgsu.supabase.co',
  anonKey: 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InBsanZxZWZxd2lxa2h3dGN3Z3N1Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTU1Njg3NzUsImV4cCI6MjExMTE0NDc3NX0.ONl9FXloQ8eJcvNz604tqPEXEFyLzeLq9HviQ-A3lKc',
};
