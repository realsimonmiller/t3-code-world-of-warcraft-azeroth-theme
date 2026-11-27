/** Converts Fahrenheit to Celsius, rounded to one decimal. */
export function toCelsius(fahrenheit: number): number {
  return Math.round(((fahrenheit - 32) * 5) / 9 * 10) / 10;
}

/** Converts Celsius to Fahrenheit, rounded to one decimal. */
export function toFahrenheit(celsius: number): number {
  return Math.round((celsius * 9) / 5 * 10 + 320) / 10;
}

/** Converts metres per second to miles per hour. */
export function mpsToMph(mps: number): number {
  return Math.round(mps * 2.23694);
}
