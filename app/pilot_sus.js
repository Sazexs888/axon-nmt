/** System Usability Scale (Brooke, 1996), Ukrainian wording adapted for the app. */
export const SUS_ITEMS = [
  'Думаю, я хотів(ла) би часто користуватися цим застосунком.',
  'Застосунок здався мені надмірно складним.',
  'Застосунком було легко користуватися.',
  'Думаю, щоб користуватися застосунком, мені потрібна була б допомога людини, яка добре знається на техніці.',
  'Різні функції застосунку добре поєднані між собою.',
  'У застосунку забагато непослідовності.',
  'Думаю, більшість людей дуже швидко навчилися б користуватися цим застосунком.',
  'Застосунок здався мені дуже незручним у користуванні.',
  'Я почувався(лася) впевнено, користуючись застосунком.',
  'Мені довелося багато чого навчитися, перш ніж я зміг(ла) користуватися застосунком.',
];

/** answers: ten integers 1..5. Returns 0..100 or null when incomplete. */
export function susScore(answers) {
  if (!Array.isArray(answers) || answers.length !== 10 || answers.some(a => !Number.isInteger(a) || a < 1 || a > 5)) return null;
  const sum = answers.reduce((total, value, index) => total + (index % 2 === 0 ? value - 1 : 5 - value), 0);
  return sum * 2.5;
}
