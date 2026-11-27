import { mpsToMph } from "./units.js";

export type Zone = "Ironforge" | "Dun Morogh" | "Kharanos" | "Loch Modan";

export interface Reading {
  zone: Zone;
  /** Temperature in degrees Fahrenheit. */
  temperature: number;
  /** Wind speed in metres per second. */
  wind: number;
  snow: boolean;
}

export function describe(reading: Reading): string {
  const sky = reading.snow ? "snow falling" : "clear skies";
  const wind = mpsToMph(reading.wind);
  return `${reading.zone}: ${reading.temperature}°F, ${sky}, wind ${wind} mph`;
}

export function warnings(reading: Reading): string[] {
  const out: string[] = [];
  if (reading.temperature < 10) out.push("Frostbite risk on the mountain paths");
  if (reading.wind > 15) out.push("Gryphon flights may be delayed");
  return out;
}
