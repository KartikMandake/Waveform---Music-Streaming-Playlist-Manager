export type Color = [number, number, number];
export type MoodPoint = { valence: number; energy: number };
const rgb = (hex: string): Color => [1, 3, 5].map(index => parseInt(hex.slice(index, index + 2), 16) / 255) as Color;
export function paletteForMood({ valence, energy }: MoodPoint): Color[] {
  const colors = energy < .45 ? ['#172554', '#0f766e', '#38bdf8']
    : energy >= .65 ? valence >= .55 ? ['#a21caf', '#f59e0b', '#f472b6'] : ['#991b1b', '#6d28d9', '#fb7185']
      : ['#14532d', '#0e7490', '#6ee7b7'];
  return colors.map(rgb);
}
function toLab(color: Color): Color {
  const [r, g, b] = color.map(value => value <= .04045 ? value / 12.92 : ((value + .055) / 1.055) ** 2.4);
  const l = Math.cbrt(.4122214708 * r + .5363325363 * g + .0514459929 * b);
  const m = Math.cbrt(.2119034982 * r + .6806995451 * g + .1073969566 * b);
  const s = Math.cbrt(.0883024619 * r + .2817188376 * g + .6299787005 * b);
  return [.2104542553 * l + .793617785 * m - .0040720468 * s, 1.9779984951 * l - 2.428592205 * m + .4505937099 * s, .0259040371 * l + .7827717662 * m - .808675766 * s];
}
function fromLab([L, a, b]: Color): Color {
  const l = (L + .3963377774 * a + .2158037573 * b) ** 3;
  const m = (L - .1055613458 * a - .0638541728 * b) ** 3;
  const s = (L - .0894841775 * a - 1.291485548 * b) ** 3;
  return [4.0767416621 * l - 3.3077115913 * m + .2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - .3413193965 * s, -.0041960863 * l - .7034186147 * m + 1.707614701 * s].map(value => Math.max(0, Math.min(1, value <= .0031308 ? value * 12.92 : 1.055 * value ** (1 / 2.4) - .055))) as Color;
}
export function interpolateColor(from: Color, to: Color, progress: number): Color {
  if (progress <= 0) return [...from];
  if (progress >= 1) return [...to];
  const start = toLab(from), end = toLab(to);
  return fromLab(start.map((value, index) => value + (end[index] - value) * progress) as Color);
}
