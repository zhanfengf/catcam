// Explicit +08:00 offsets keep the season independent of the visitor's timezone.
export const CHRISTMAS_THEME_START = Date.parse('2026-12-22T00:00:00+08:00');
export const CHRISTMAS_THEME_END = Date.parse('2026-12-31T00:00:00+08:00');

export function isChristmasTheme(at = Date.now()) {
  return at >= CHRISTMAS_THEME_START && at < CHRISTMAS_THEME_END;
}
