// Official УЦОЯО NMT 100–200 conversion tables (2025/2026 scale).
// Provides an indicative 100–200 score from raw test points (or scaled from shortened variants).

const THRESHOLDS = {
  math: { minRaw: 5, maxRaw: 32 },
  ukrainian: { minRaw: 7, maxRaw: 45 },
  history: { minRaw: 8, maxRaw: 54 },
  english: { minRaw: 5, maxRaw: 32 },
};

// Official anchor points [rawScore, nmtScore] interpolated linearly between anchors.
const ANCHORS = {
  math: [[5, 100], [6, 108], [7, 115], [8, 123], [9, 131], [10, 134], [12, 140], [15, 148], [18, 152], [20, 156], [22, 162], [24, 168], [26, 174], [28, 181], [30, 189], [31, 194], [32, 200]],
  ukrainian: [[7, 100], [8, 106], [10, 118], [12, 128], [15, 136], [18, 142], [22, 148], [26, 154], [30, 160], [34, 168], [38, 176], [41, 185], [43, 192], [45, 200]],
  history: [[8, 100], [10, 110], [13, 124], [16, 132], [20, 139], [25, 145], [30, 151], [35, 157], [40, 164], [45, 173], [49, 184], [52, 193], [54, 200]],
  english: [[5, 100], [6, 109], [8, 123], [10, 131], [12, 137], [15, 144], [18, 150], [21, 157], [24, 166], [27, 176], [29, 184], [31, 194], [32, 200]],
};

export function estimateNmt200(subjectId, rawScore, maxScore) {
  const cfg = THRESHOLDS[subjectId];
  const pts = ANCHORS[subjectId];
  if (!cfg || !pts || !maxScore || maxScore <= 0) return null;
  const scaledRaw = maxScore === cfg.maxRaw ? rawScore : (rawScore / maxScore) * cfg.maxRaw;
  const rounded = Math.round(scaledRaw);
  if (rounded < cfg.minRaw) {
    return { passed: false, score200: null, scaledRaw: rounded, minRaw: cfg.minRaw, maxRaw: cfg.maxRaw, scaledFromShort: maxScore !== cfg.maxRaw };
  }
  if (rounded >= cfg.maxRaw) {
    return { passed: true, score200: 200, scaledRaw: cfg.maxRaw, minRaw: cfg.minRaw, maxRaw: cfg.maxRaw, scaledFromShort: maxScore !== cfg.maxRaw };
  }
  for (let i = 0; i < pts.length - 1; i++) {
    const [x0, y0] = pts[i];
    const [x1, y1] = pts[i + 1];
    if (scaledRaw >= x0 && scaledRaw <= x1) {
      const t = x1 === x0 ? 0 : (scaledRaw - x0) / (x1 - x0);
      return { passed: true, score200: Math.round(y0 + t * (y1 - y0)), scaledRaw: rounded, minRaw: cfg.minRaw, maxRaw: cfg.maxRaw, scaledFromShort: maxScore !== cfg.maxRaw };
    }
  }
  return { passed: true, score200: 100, scaledRaw: rounded, minRaw: cfg.minRaw, maxRaw: cfg.maxRaw, scaledFromShort: maxScore !== cfg.maxRaw };
}
