import React, { useState, useRef, useEffect, useCallback } from 'react';
import { Check, RotateCcw, ArrowLeft, Scan, Sparkles, CheckCircle2 } from 'lucide-react';
import { orderQuad, warpPerspectiveCanvas } from '../../utils/geometry';

/**
 * Interactive 4-corner review and adjustment component.
 * Allows the user to view detected corners, drag them if needed,
 * and click OK to proceed to showing ONLY the cropped document.
 */
export default function CornerReviewView({
  imageFile,
  initialCorners,
  imageDimensions,
  onConfirmCorners,
  onRetake,
  documentType,
}) {
  const [corners, setCorners] = useState(() => {
    if (initialCorners && initialCorners.length === 4) {
      try {
        return orderQuad(initialCorners);
      } catch (e) {
        return initialCorners;
      }
    }
    // Default fallback
    const w = imageDimensions?.width || 800;
    const h = imageDimensions?.height || 600;
    const px = w * 0.05;
    const py = h * 0.05;
    return [
      [px, py],
      [w - px, py],
      [w - px, h - py],
      [px, h - py],
    ];
  });

  const [imageUrl, setImageUrl] = useState(null);
  const [naturalDims, setNaturalDims] = useState(imageDimensions || { width: 0, height: 0 });
  const [draggingIdx, setDraggingIdx] = useState(null);
  const [isCropping, setIsCropping] = useState(false);

  const containerRef = useRef(null);
  const imgRef = useRef(null);
  const svgRef = useRef(null);

  useEffect(() => {
    if (imageFile) {
      const url = URL.createObjectURL(imageFile);
      setImageUrl(url);
      return () => URL.revokeObjectURL(url);
    }
  }, [imageFile]);

  const handleImageLoad = (e) => {
    const nw = e.target.naturalWidth;
    const nh = e.target.naturalHeight;
    setNaturalDims({ width: nw, height: nh });

    // If initialCorners were not provided, initialize to 90% frame
    if (!initialCorners || initialCorners.length !== 4) {
      const px = nw * 0.06;
      const py = nh * 0.06;
      setCorners([
        [px, py],
        [nw - px, py],
        [nw - px, nh - py],
        [px, nh - py],
      ]);
    }
  };

  // Convert client (screen) coordinates to natural image coordinates
  const clientToImageCoords = useCallback((clientX, clientY) => {
    if (!imgRef.current) return null;
    const rect = imgRef.current.getBoundingClientRect();
    const scaleX = naturalDims.width / rect.width;
    const scaleY = naturalDims.height / rect.height;

    let x = (clientX - rect.left) * scaleX;
    let y = (clientY - rect.top) * scaleY;

    // Clamp within image bounds
    x = Math.max(0, Math.min(naturalDims.width, x));
    y = Math.max(0, Math.min(naturalDims.height, y));

    return [x, y];
  }, [naturalDims]);

  // Handle pointer down on a corner handle
  const handlePointerDown = (idx, e) => {
    e.preventDefault();
    e.stopPropagation();
    setDraggingIdx(idx);
  };

  // Handle pointer move during drag
  const handlePointerMove = useCallback((e) => {
    if (draggingIdx === null) return;
    const clientX = e.clientX || (e.touches && e.touches[0]?.clientX);
    const clientY = e.clientY || (e.touches && e.touches[0]?.clientY);
    if (clientX === undefined || clientY === undefined) return;

    const coords = clientToImageCoords(clientX, clientY);
    if (!coords) return;

    setCorners((prev) => {
      const updated = [...prev];
      updated[draggingIdx] = coords;
      return updated;
    });
  }, [draggingIdx, clientToImageCoords]);

  // Handle pointer up to stop drag
  const handlePointerUp = useCallback(() => {
    if (draggingIdx !== null) {
      setDraggingIdx(null);
    }
  }, [draggingIdx]);

  useEffect(() => {
    if (draggingIdx !== null) {
      window.addEventListener('mousemove', handlePointerMove);
      window.addEventListener('mouseup', handlePointerUp);
      window.addEventListener('touchmove', handlePointerMove, { passive: false });
      window.addEventListener('touchend', handlePointerUp);
      return () => {
        window.removeEventListener('mousemove', handlePointerMove);
        window.removeEventListener('mouseup', handlePointerUp);
        window.removeEventListener('touchmove', handlePointerMove);
        window.removeEventListener('touchend', handlePointerUp);
      };
    }
  }, [draggingIdx, handlePointerMove, handlePointerUp]);

  // Reset corners to detected or frame defaults
  const handleResetCorners = () => {
    if (initialCorners && initialCorners.length === 4) {
      setCorners(orderQuad(initialCorners));
    } else {
      const w = naturalDims.width || 800;
      const h = naturalDims.height || 600;
      const px = w * 0.05;
      const py = h * 0.05;
      setCorners([
        [px, py],
        [w - px, py],
        [w - px, h - py],
        [px, h - py],
      ]);
    }
  };

  // "OK" Button Click: Apply warp and transition to cropped-only view
  const handleConfirmOK = async () => {
    if (!imgRef.current) return;
    setIsCropping(true);

    try {
      const ordered = orderQuad(corners);
      // Generate instant client perspective crop
      const cropped = await warpPerspectiveCanvas(imgRef.current, ordered);
      onConfirmCorners(ordered, cropped);
    } catch (err) {
      console.warn('Client warp failed, falling back to server crop:', err);
      const ordered = orderQuad(corners);
      onConfirmCorners(ordered, null);
    } finally {
      setIsCropping(false);
    }
  };

  const cornerLabels = ['Top-Left', 'Top-Right', 'Bottom-Right', 'Bottom-Left'];
  const shortLabels = ['TL', 'TR', 'BR', 'BL'];

  // SVG points string for quadrilateral polygon
  const svgPolygonPoints = corners
    ? corners.map(([x, y]) => `${x},${y}`).join(' ')
    : '';

  // Outer SVG mask path (dim outside, transparent inside)
  const svgMaskPath = naturalDims.width > 0 && corners.length === 4
    ? `M 0,0 L ${naturalDims.width},0 L ${naturalDims.width},${naturalDims.height} L 0,${naturalDims.height} Z ` +
      `M ${corners[0][0]},${corners[0][1]} ` +
      `L ${corners[3][0]},${corners[3][1]} ` +
      `L ${corners[2][0]},${corners[2][1]} ` +
      `L ${corners[1][0]},${corners[1][1]} Z`
    : '';

  return (
    <div className="w-full max-w-4xl mx-auto space-y-4">
      {/* Top Banner with Instructions */}
      <div className="bg-white rounded-2xl p-5 border border-brand-border shadow-sm flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="inline-flex items-center gap-1.5 px-3 py-0.5 rounded-full text-xs font-bold bg-amber-50 text-brand-golden border border-brand-border">
              <Sparkles className="w-3.5 h-3.5 text-brand-yellow fill-brand-yellow" />
              <span>DocAligner Detection</span>
            </span>
            <span className="text-xs text-brand-muted font-medium">
              {documentType === 'bill' ? 'Bill / Invoice' : 'Bank Passbook'}
            </span>
          </div>
          <h3 className="text-lg font-bold text-brand-text">
            Four Corners Detected
          </h3>
          <p className="text-xs text-brand-muted mt-0.5">
            The 4 document corners have been detected. Drag any corner handle to adjust if needed, then click <b>OK</b> to crop.
          </p>
        </div>

        {/* Action Buttons Header */}
        <div className="flex items-center gap-3 w-full sm:w-auto justify-end">
          <button
            type="button"
            onClick={onRetake}
            className="px-3.5 py-2.5 rounded-xl border border-brand-border text-brand-text text-xs font-medium hover:bg-brand-bg flex items-center gap-1.5 transition-colors"
          >
            <ArrowLeft className="w-4 h-4 text-brand-muted" />
            <span>Retake</span>
          </button>

          <button
            type="button"
            onClick={handleResetCorners}
            className="px-3.5 py-2.5 rounded-xl border border-brand-border text-brand-text text-xs font-medium hover:bg-brand-bg flex items-center gap-1.5 transition-colors"
            title="Reset to initial detected corners"
          >
            <RotateCcw className="w-4 h-4 text-brand-golden" />
            <span>Reset</span>
          </button>

          {/* THE PROMINENT "OK" BUTTON */}
          <button
            type="button"
            onClick={handleConfirmOK}
            disabled={isCropping}
            className="px-7 py-2.5 rounded-xl bg-brand-yellow hover:bg-brand-golden text-brand-text font-extrabold text-sm shadow-md hover:shadow-lg transition-all flex items-center gap-2 border-2 border-brand-golden"
          >
            <Check className="w-5 h-5 stroke-[3]" />
            <span>{isCropping ? 'Cropping...' : 'OK'}</span>
          </button>
        </div>
      </div>

      {/* Main Document & Corner Overlay Workspace */}
      <div
        ref={containerRef}
        className="relative bg-gray-900 rounded-2xl overflow-hidden border border-brand-border select-none flex items-center justify-center p-2 min-h-[260px] sm:min-h-[400px] max-h-[54vh] sm:max-h-[70vh]"
        style={{ touchAction: 'none' }}
      >
        {imageUrl ? (
          <div className="relative inline-block max-w-full max-h-[52vh] sm:max-h-[68vh]">
            <img
              ref={imgRef}
              src={imageUrl}
              alt="Scan preview for corner alignment"
              onLoad={handleImageLoad}
              className="max-w-full max-h-[52vh] sm:max-h-[68vh] w-auto h-auto object-contain block mx-auto pointer-events-none rounded-lg"
              draggable={false}
            />

            {/* SVG Interactive Overlay */}
            {naturalDims.width > 0 && (
              <svg
                ref={svgRef}
                viewBox={`0 0 ${naturalDims.width} ${naturalDims.height}`}
                className="absolute inset-0 w-full h-full"
                style={{ overflow: 'visible' }}
              >
                {/* 1. Dimmed background outside detected quadrilateral */}
                {svgMaskPath && (
                  <path
                    d={svgMaskPath}
                    fill="rgba(0, 0, 0, 0.5)"
                    fillRule="evenodd"
                    className="pointer-events-none"
                  />
                )}

                {/* 2. Quadrilateral fill & border */}
                <polygon
                  points={svgPolygonPoints}
                  fill="rgba(250, 204, 21, 0.12)"
                  stroke="#EAB308"
                  strokeWidth={Math.max(naturalDims.width, naturalDims.height) * 0.004}
                  strokeDasharray="6,4"
                  className="pointer-events-none"
                />

                {/* 3. Draggable Corner Pin Handles */}
                {corners.map(([x, y], idx) => {
                  const isHovered = draggingIdx === idx;
                  const radius = Math.max(naturalDims.width, naturalDims.height) * 0.026;
                  const label = shortLabels[idx];

                  return (
                    <g
                      key={idx}
                      className="cursor-move"
                      onMouseDown={(e) => handlePointerDown(idx, e)}
                      onTouchStart={(e) => handlePointerDown(idx, e)}
                    >
                      {/* Generous touch target for mobile fingers */}
                      <circle
                        cx={x}
                        cy={y}
                        r={radius * 2.8}
                        fill="transparent"
                      />

                      {/* Outer pulsing ring */}
                      <circle
                        cx={x}
                        cy={y}
                        r={isHovered ? radius * 1.5 : radius * 1.2}
                        fill="rgba(250, 204, 21, 0.35)"
                        className="transition-all duration-150"
                      />

                      {/* Main corner circle */}
                      <circle
                        cx={x}
                        cy={y}
                        r={radius}
                        fill="#FACC15"
                        stroke="#1F2937"
                        strokeWidth={Math.max(naturalDims.width, naturalDims.height) * 0.0035}
                        className="shadow-lg"
                      />

                      {/* Corner Label */}
                      <text
                        x={x}
                        y={y + radius * 0.35}
                        textAnchor="middle"
                        fill="#1F2937"
                        fontSize={radius * 0.9}
                        fontWeight="bold"
                        fontFamily="sans-serif"
                        className="pointer-events-none select-none"
                      >
                        {label}
                      </text>
                    </g>
                  );
                })}
              </svg>
            )}
          </div>
        ) : (
          <div className="text-white text-xs py-20">Loading document preview...</div>
        )}
      </div>

      {/* Bottom helper tip bar & Sticky Thumb-Friendly OK Button */}
      <div className="sticky bottom-2 z-20 sm:static bg-white/95 sm:bg-white backdrop-blur-md rounded-2xl p-3 sm:p-4 border border-brand-border shadow-lg sm:shadow-sm flex flex-col sm:flex-row items-center justify-between gap-3 text-xs">
        <div className="flex items-center gap-2 text-brand-muted">
          <CheckCircle2 className="w-4 h-4 text-emerald-600 flex-shrink-0" />
          <span className="text-[11px] sm:text-xs">
            <b>Corners ready:</b> {corners.map((c, i) => `${shortLabels[i]} [${Math.round(c[0])}, ${Math.round(c[1])}]`).join(' • ')}
          </span>
        </div>

        <button
          type="button"
          onClick={handleConfirmOK}
          disabled={isCropping}
          className="w-full sm:w-auto px-8 py-3 bg-brand-yellow hover:bg-brand-golden text-brand-text font-black text-base rounded-xl shadow-md hover:shadow-lg transition-all flex items-center justify-center gap-2 border-2 border-brand-golden active:scale-95"
        >
          <Check className="w-5 h-5 stroke-[3]" />
          <span>{isCropping ? 'Cropping...' : 'OK — Crop Document'}</span>
        </button>
      </div>
    </div>
  );
}
