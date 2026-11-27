/**
 * Geometry & Homography utilities for document perspective correction.
 * Adapted with DocAligner/ml-web-scanner quadrilateral principles.
 */

/**
 * Order four points as [TL, TR, BR, BL]
 * @param {Array<{x: number, y: number}> | Array<[number, number]>} points
 * @returns {Array<[number, number]>}
 */
export function orderQuad(points) {
  if (!points || points.length !== 4) {
    throw new Error('orderQuad expects exactly 4 points');
  }

  // Normalize points to {x, y}
  const pts = points.map((p) => {
    if (Array.isArray(p)) return { x: Number(p[0]), y: Number(p[1]) };
    return { x: Number(p.x), y: Number(p.y) };
  });

  const cx = (pts[0].x + pts[1].x + pts[2].x + pts[3].x) / 4;
  const cy = (pts[0].y + pts[1].y + pts[2].y + pts[3].y) / 4;

  const sorted = [...pts].sort(
    (a, b) => Math.atan2(a.y - cy, a.x - cx) - Math.atan2(b.y - cy, b.x - cx)
  );

  let start = 0;
  let best = Infinity;
  for (let i = 0; i < 4; i++) {
    const s = sorted[i].x + sorted[i].y;
    if (s < best) {
      best = s;
      start = i;
    }
  }

  const ordered = [
    sorted[start],
    sorted[(start + 1) % 4],
    sorted[(start + 2) % 4],
    sorted[(start + 3) % 4],
  ];

  return ordered.map((p) => [p.x, p.y]);
}

/**
 * Compute 3x3 homography matrix mapping src -> dst.
 */
export function computeHomography(src, dst) {
  const a = [];
  const b = [];

  for (let i = 0; i < 4; i++) {
    const x = src[i][0];
    const y = src[i][1];
    const u = dst[i][0];
    const v = dst[i][1];

    a.push([x, y, 1, 0, 0, 0, -x * u, -y * u]);
    b.push(u);
    a.push([0, 0, 0, x, y, 1, -x * v, -y * v]);
    b.push(v);
  }

  const n = 8;
  for (let col = 0; col < n; col++) {
    let pivot = col;
    for (let row = col + 1; row < n; row++) {
      if (Math.abs(a[row][col]) > Math.abs(a[pivot][col])) pivot = row;
    }
    if (Math.abs(a[pivot][col]) < 1e-12) {
      throw new Error('Singular matrix in homography calculation');
    }
    if (pivot !== col) {
      [a[col], a[pivot]] = [a[pivot], a[col]];
      [b[col], b[pivot]] = [b[pivot], b[col]];
    }
    const div = a[col][col];
    for (let k = col; k < n; k++) a[col][k] /= div;
    b[col] /= div;
    for (let row = 0; row < n; row++) {
      if (row === col) continue;
      const factor = a[row][col];
      if (factor === 0) continue;
      for (let k = col; k < n; k++) a[row][k] -= factor * a[col][k];
      b[row] -= factor * b[col];
    }
  }

  const h = new Float64Array(9);
  for (let i = 0; i < 8; i++) h[i] = b[i];
  h[8] = 1;
  return h;
}

/**
 * Warp and crop an image using confirmed 4 corners.
 * Returns a high quality warped canvas or data URL.
 */
export function warpPerspectiveCanvas(imageSource, corners) {
  return new Promise((resolve, reject) => {
    try {
      const ordered = orderQuad(corners);
      const [tl, tr, br, bl] = ordered;

      const dist = (p1, p2) => Math.hypot(p2[0] - p1[0], p2[1] - p1[1]);
      const wTop = dist(tl, tr);
      const wBottom = dist(bl, br);
      const hLeft = dist(tl, bl);
      const hRight = dist(tr, br);

      let targetW = Math.max(100, Math.round((wTop + wBottom) / 2));
      let targetH = Math.max(100, Math.round((hLeft + hRight) / 2));

      // Limit target dimensions for performance while maintaining high resolution
      const MAX_EDGE = 2400;
      if (targetW > MAX_EDGE || targetH > MAX_EDGE) {
        const scale = MAX_EDGE / Math.max(targetW, targetH);
        targetW = Math.round(targetW * scale);
        targetH = Math.round(targetH * scale);
      }

      // Prepare source canvas
      const srcCanvas = document.createElement('canvas');
      const naturalW = imageSource.naturalWidth || imageSource.videoWidth || imageSource.width;
      const naturalH = imageSource.naturalHeight || imageSource.videoHeight || imageSource.height;
      srcCanvas.width = naturalW;
      srcCanvas.height = naturalH;
      const srcCtx = srcCanvas.getContext('2d');
      srcCtx.drawImage(imageSource, 0, 0, naturalW, naturalH);
      const srcData = srcCtx.getImageData(0, 0, naturalW, naturalH);

      // Destination points
      const dstRect = [
        [0, 0],
        [targetW - 1, 0],
        [targetW - 1, targetH - 1],
        [0, targetH - 1],
      ];

      // Homography mapping destination -> source
      const h = computeHomography(dstRect, ordered);

      // Destination canvas & data
      const dstCanvas = document.createElement('canvas');
      dstCanvas.width = targetW;
      dstCanvas.height = targetH;
      const dstCtx = dstCanvas.getContext('2d');
      const dstData = dstCtx.createImageData(targetW, targetH);

      const sData = srcData.data;
      const dData = dstData.data;
      const sw = naturalW;
      const sh = naturalH;

      for (let v = 0; v < targetH; v++) {
        let X = h[1] * v + h[2];
        let Y = h[4] * v + h[5];
        let W = h[7] * v + h[8];
        let outIdx = v * targetW * 4;

        for (let u = 0; u < targetW; u++, X += h[0], Y += h[3], W += h[6], outIdx += 4) {
          const sx = X / W;
          const sy = Y / W;
          const x0 = Math.floor(sx);
          const y0 = Math.floor(sy);

          if (x0 < 0 || y0 < 0 || x0 >= sw - 1 || y0 >= sh - 1) {
            dData[outIdx + 3] = 255;
            continue;
          }

          const fx = sx - x0;
          const fy = sy - y0;
          const w00 = (1 - fx) * (1 - fy);
          const w10 = fx * (1 - fy);
          const w01 = (1 - fx) * fy;
          const w11 = fx * fy;

          const i00 = (y0 * sw + x0) * 4;
          const i10 = i00 + 4;
          const i01 = i00 + sw * 4;
          const i11 = i01 + 4;

          dData[outIdx] = Math.round(
            sData[i00] * w00 + sData[i10] * w10 + sData[i01] * w01 + sData[i11] * w11
          );
          dData[outIdx + 1] = Math.round(
            sData[i00 + 1] * w00 + sData[i10 + 1] * w10 + sData[i01 + 1] * w01 + sData[i11 + 1] * w11
          );
          dData[outIdx + 2] = Math.round(
            sData[i00 + 2] * w00 + sData[i10 + 2] * w10 + sData[i01 + 2] * w01 + sData[i11 + 2] * w11
          );
          dData[outIdx + 3] = 255;
        }
      }

      dstCtx.putImageData(dstData, 0, 0);

      const dataUrl = dstCanvas.toDataURL('image/jpeg', 0.92);
      dstCanvas.toBlob(
        (blob) => {
          resolve({
            dataUrl,
            blob,
            width: targetW,
            height: targetH,
          });
        },
        'image/jpeg',
        0.92
      );
    } catch (err) {
      reject(err);
    }
  });
}
