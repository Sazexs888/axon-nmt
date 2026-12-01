// Official УЦОЯО / МОН NMT 2026 conversion tables (100–200 scale, Порядок прийому, Додаток 5).
// Exact per-point mapping for standard NMT blocks; shortened blocks scale proportionally.

const TABLES = {
  math: {
    minRaw: 5,
    maxRaw: 32,
    points: {
      5: 100, 6: 108, 7: 115, 8: 123, 9: 131, 10: 134, 11: 137, 12: 140,
      13: 143, 14: 145, 15: 147, 16: 148, 17: 149, 18: 150, 19: 151, 20: 152,
      21: 155, 22: 159, 23: 163, 24: 167, 25: 170, 26: 173, 27: 176, 28: 180,
      29: 184, 30: 189, 31: 194, 32: 200,
    },
  },
  ukrainian: {
    minRaw: 8,
    maxRaw: 45,
    points: {
      8: 100, 9: 105, 10: 110, 11: 120, 12: 125, 13: 130, 14: 134, 15: 136,
      16: 138, 17: 140, 18: 142, 19: 143, 20: 144, 21: 145, 22: 146, 23: 148,
      24: 149, 25: 150, 26: 152, 27: 154, 28: 156, 29: 157, 30: 159, 31: 160,
      32: 162, 33: 163, 34: 165, 35: 167, 36: 170, 37: 172, 38: 175, 39: 177,
      40: 180, 41: 183, 42: 186, 43: 191, 44: 195, 45: 200,
    },
  },
  history: {
    minRaw: 9,
    maxRaw: 54,
    points: {
      9: 100, 10: 105, 11: 110, 12: 115, 13: 120, 14: 125, 15: 130, 16: 132,
      17: 134, 18: 136, 19: 138, 20: 140, 21: 141, 22: 142, 23: 143, 24: 144,
      25: 145, 26: 146, 27: 147, 28: 148, 29: 149, 30: 150, 31: 151, 32: 152,
      33: 154, 34: 156, 35: 158, 36: 160, 37: 163, 38: 166, 39: 168, 40: 169,
      41: 170, 42: 172, 43: 173, 44: 175, 45: 177, 46: 179, 47: 181, 48: 183,
      49: 185, 50: 188, 51: 191, 52: 194, 53: 197, 54: 200,
    },
  },
  english: {
    minRaw: 5,
    maxRaw: 32,
    points: {
      5: 100, 6: 109, 7: 118, 8: 125, 9: 131, 10: 134, 11: 137, 12: 140,
      13: 143, 14: 145, 15: 147, 16: 148, 17: 149, 18: 150, 19: 151, 20: 152,
      21: 153, 22: 155, 23: 157, 24: 159, 25: 162, 26: 166, 27: 169, 28: 173,
      29: 179, 30: 185, 31: 191, 32: 200,
    },
  },
};

export function estimateNmt200(subjectId, rawScore, maxScore) {
  const cfg = TABLES[subjectId];
  if (!cfg || !Number.isFinite(rawScore) || !Number.isFinite(maxScore) || maxScore <= 0) return null;
  const scaledFromShort = maxScore !== cfg.maxRaw;
  const scaledRaw = scaledFromShort ? (rawScore / maxScore) * cfg.maxRaw : rawScore;
  const rounded = Math.round(scaledRaw);
  if (rounded < cfg.minRaw) {
    return { passed: false, score200: null, scaledRaw: rounded, minRaw: cfg.minRaw, maxRaw: cfg.maxRaw, scaledFromShort };
  }
  const clamped = Math.min(cfg.maxRaw, rounded);
  const score200 = cfg.points[clamped] ?? 100;
  return { passed: true, score200, scaledRaw: clamped, minRaw: cfg.minRaw, maxRaw: cfg.maxRaw, scaledFromShort };
}
