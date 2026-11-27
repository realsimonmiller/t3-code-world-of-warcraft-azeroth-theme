import { describe, warnings, type Reading } from "./forecast.js";

const today: Reading[] = [
  { zone: "Ironforge", temperature: 64, wind: 0, snow: false },
  { zone: "Dun Morogh", temperature: 18, wind: 9, snow: true },
  { zone: "Kharanos", temperature: 7, wind: 17, snow: true },
];

for (const reading of today) {
  console.log(describe(reading));
  for (const warning of warnings(reading)) console.log(`  ! ${warning}`);
}
