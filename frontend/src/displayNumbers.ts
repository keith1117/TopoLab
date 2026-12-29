// Shift the decimal digits so e.g. 29% and 0.29 share the same round-trip
// spelling. Binary multiplication can otherwise put 28.999… in the other box.
function shift(value: number, places: number) {
  const [digits, exponent = "0"] = String(value).split("e");
  return Number(`${digits}e${Number(exponent) + places}`);
}

export function toPercent(fraction: number) {
  return shift(fraction, 2);
}

export function fromPercent(percentage: string) {
  return percentage === "" ? "" : String(shift(Number(percentage), -2));
}

export function targetPercent(fraction: number, padded = false) {
  const value = toPercent(fraction);
  const fixed = value.toFixed(2);
  return `${padded && Number(fixed) === value ? fixed : value}%`;
}

// The server supplies the verdict, including any plateau rule. This only
// compares the reported change and tolerance without rounding across the line.
export function densityReading(value: number, tolerance: number) {
  const compact = Number(value.toPrecision(4));
  const ambiguous = Math.sign(compact - tolerance) !== Math.sign(value - tolerance);
  const relation = value === tolerance ? "at " : !ambiguous ? "" : value > tolerance ? "above " : "below ";
  return { value: String(ambiguous ? value : compact), note: `${relation}tolerance ${tolerance}` };
}
