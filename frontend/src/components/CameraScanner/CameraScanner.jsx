import React, { useState, useRef, useEffect, useCallback } from 'react';
import {
  Camera,
  RefreshCw,
  SwitchCamera,
  X,
  Smartphone,
  CheckCircle2,
  Scan,
  Sparkles,
  Lock
} from 'lucide-react';
import { detectCorners } from '../../services/api';
import { warpPerspectiveCanvas } from '../../utils/geometry';

export default function CameraScanner({
  onImageReady,
  onAutoCroppedCapture,
  onCancel,
  isProcessing
}) {
  const videoRef = useRef(null);
  const canvasRef = useRef(null);
  const sampleCanvasRef = useRef(null);
  const streamRef = useRef(null);
  const fileInputRef = useRef(null);
  const inFlightRef = useRef(false);

  const [cameraState, setCameraState] = useState('initializing'); // initializing, active, error
  const [errorMessage, setErrorMessage] = useState(null);
  const [facingMode, setFacingMode] = useState('environment'); // 'environment' (back) or 'user' (front)
  const [availableDevices, setAvailableDevices] = useState([]);

  // Real-time corner detection state
  const [hasValidDetection, setHasValidDetection] = useState(false);
  const [detectedNormCorners, setDetectedNormCorners] = useState(null);
  const [isCapturing, setIsCapturing] = useState(false);

  // Stop camera tracks cleanly
  const stopStream = useCallback(() => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
  }, []);

  // Initialize camera stream with progressive fallback constraints
  const startCamera = useCallback(async (mode = facingMode) => {
    stopStream();
    setCameraState('initializing');
    setErrorMessage(null);
    setHasValidDetection(false);
    setDetectedNormCorners(null);

    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      setCameraState('error');
      setErrorMessage(
        'In-browser live camera stream is not supported by this browser or origin. ' +
        'Please use the "Take Photo with Camera" button below.'
      );
      return;
    }

    // 7-second watchdog timer: if browser hangs or permission is unhandled
    const watchdogTimer = setTimeout(() => {
      setCameraState((curr) => {
        if (curr === 'initializing') {
          setErrorMessage('Camera stream took too long to start. You can take a photo directly with your device camera.');
          return 'error';
        }
        return curr;
      });
    }, 7000);

    try {
      try {
        const devices = await navigator.mediaDevices.enumerateDevices();
        const videoInputs = devices.filter((d) => d.kind === 'videoinput');
        setAvailableDevices(videoInputs);
      } catch (err) {
        console.warn('Could not enumerate devices:', err);
      }

      let stream = null;

      // Attempt 1: Ideal environment camera
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          video: {
            facingMode: { ideal: mode },
            width: { ideal: 1280 },
            height: { ideal: 720 },
          },
          audio: false,
        });
      } catch (err1) {
        // Attempt 2: Simple facingMode
        try {
          stream = await navigator.mediaDevices.getUserMedia({
            video: { facingMode: mode },
            audio: false,
          });
        } catch (err2) {
          // Attempt 3: Any video device
          stream = await navigator.mediaDevices.getUserMedia({
            video: true,
            audio: false,
          });
        }
      }

      clearTimeout(watchdogTimer);
      streamRef.current = stream;

      // Ensure video element receives stream and plays cleanly
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        videoRef.current.setAttribute('playsinline', 'true');
        videoRef.current.setAttribute('muted', 'true');
        try {
          const playPromise = videoRef.current.play();
          if (playPromise !== undefined) {
            playPromise.catch((err) => {
              console.warn('Video play warning:', err);
            });
          }
        } catch (playErr) {
          console.warn('Video play error:', playErr);
        }
      }

      // Transition to active immediately so the video feed renders
      setCameraState('active');
    } catch (err) {
      clearTimeout(watchdogTimer);
      console.error('Camera initialization error:', err);
      setCameraState('error');
      if (err.name === 'NotAllowedError' || err.name === 'PermissionDeniedError') {
        setErrorMessage('Camera permission was denied. Please allow camera permissions in your browser or tap the button below.');
      } else if (err.name === 'NotFoundError' || err.name === 'DevicesNotFoundError') {
        setErrorMessage('No camera device detected on your system.');
      } else if (err.name === 'NotReadableError' || err.name === 'TrackStartError') {
        setErrorMessage('Camera is currently in use by another application or tab.');
      } else {
        setErrorMessage(`Unable to access camera: ${err.message || 'Permission or device error'}`);
      }
    }
  }, [facingMode, stopStream]);

  useEffect(() => {
    startCamera();
    return () => {
      stopStream();
    };
  }, [startCamera, stopStream]);

  // Real-time live frame corner detection loop
  useEffect(() => {
    if (cameraState !== 'active') return;

    let isMounted = true;
    let prevThumb = null;
    const thumbCanvas = document.createElement('canvas');
    thumbCanvas.width = 64;
    thumbCanvas.height = 64;
    const thumbCtx = thumbCanvas.getContext('2d', { willReadFrequently: true });

    const intervalId = setInterval(() => {
      if (!isMounted || inFlightRef.current || isCapturing) return;
      if (!videoRef.current || videoRef.current.readyState < 2) return;

      const video = videoRef.current;
      const vw = video.videoWidth;
      const vh = video.videoHeight;
      if (!vw || !vh) return;

      // Fast 64x64 frame-diff check: skip redundant backend calls when camera & doc are steady
      thumbCtx.drawImage(video, 0, 0, 64, 64);
      const currData = thumbCtx.getImageData(0, 0, 64, 64).data;
      if (prevThumb) {
        let diffSum = 0;
        for (let i = 0; i < currData.length; i += 16) {
          diffSum += Math.abs(currData[i] - prevThumb[i]);
        }
        const meanDiff = diffSum / (currData.length / 16);
        if (meanDiff < 1.2) {
          return;
        }
      }
      prevThumb = new Uint8ClampedArray(currData);

      if (!sampleCanvasRef.current) {
        sampleCanvasRef.current = document.createElement('canvas');
      }
      const canvas = sampleCanvasRef.current;
      const targetW = 640;
      const targetH = Math.round((targetW * vh) / vw);
      canvas.width = targetW;
      canvas.height = targetH;

      const ctx = canvas.getContext('2d');
      ctx.drawImage(video, 0, 0, targetW, targetH);

      canvas.toBlob(
        async (blob) => {
          if (!blob || !isMounted || inFlightRef.current) return;
          inFlightRef.current = true;

          try {
            const res = await detectCorners(blob);
            if (!isMounted) return;

            // Check if DocAligner or geometric contour successfully found the 4 document corners
            if (
              res &&
              res.corners &&
              res.corners.length === 4 &&
              res.method !== 'frame_boundary'
            ) {
              const norm = res.corners.map(([x, y]) => [
                x / res.dimensions.width,
                y / res.dimensions.height,
              ]);
              setDetectedNormCorners(norm);
              setHasValidDetection(true);
            } else {
              setHasValidDetection(false);
            }
          } catch (e) {
            if (isMounted) setHasValidDetection(false);
          } finally {
            inFlightRef.current = false;
          }
        },
        'image/jpeg',
        0.7
      );
    }, 380);

    return () => {
      isMounted = false;
      clearInterval(intervalId);
    };
  }, [cameraState, isCapturing]);

  // Flip camera (environment <-> user)
  const toggleCameraFacing = () => {
    const nextMode = facingMode === 'environment' ? 'user' : 'environment';
    setFacingMode(nextMode);
    startCamera(nextMode);
  };

  // Capture document: ONLY available when 4 corners are detected!
  // Automatically perspective-crops the document to remove ALL excess background.
  const handleCapture = async () => {
    if (!videoRef.current || isCapturing || !hasValidDetection || !detectedNormCorners) {
      return;
    }
    setIsCapturing(true);

    const video = videoRef.current;
    const width = video.videoWidth > 0 ? video.videoWidth : 1280;
    const height = video.videoHeight > 0 ? video.videoHeight : 720;

    const canvas = canvasRef.current || document.createElement('canvas');
    canvas.width = width;
    canvas.height = height;

    const ctx = canvas.getContext('2d');
    ctx.drawImage(video, 0, 0, width, height);

    // Stop live stream immediately
    stopStream();

    // Map normalized corners to full-res image coordinates
    const fullCorners = detectedNormCorners.map(([nx, ny]) => [
      Math.round(nx * width),
      Math.round(ny * height),
    ]);

    // Automatically perspective-crop the document (excess background removed)
    let croppedData = null;
    try {
      croppedData = await warpPerspectiveCanvas(canvas, fullCorners);
    } catch (cropErr) {
      console.warn('Client perspective warp fallback:', cropErr);
    }

    canvas.toBlob(
      (blob) => {
        if (blob) {
          let fileToSend;
          try {
            fileToSend = new File([blob], `scan_${Date.now()}.jpg`, { type: 'image/jpeg' });
          } catch (e) {
            fileToSend = blob;
            fileToSend.name = `scan_${Date.now()}.jpg`;
          }

          if (onAutoCroppedCapture) {
            // Fast direct path: Automatically cropped! Excess background removed!
            onAutoCroppedCapture(fileToSend, fullCorners, croppedData);
          } else if (onImageReady) {
            onImageReady(fileToSend);
          }
        }
        setIsCapturing(false);
      },
      'image/jpeg',
      0.95
    );
  };

  // Native phone camera fallback handler (used when live stream is unavailable/error)
  const handleNativeCameraCapture = (e) => {
    const file = e.target.files && e.target.files[0];
    if (!file) return;

    stopStream();
    if (onImageReady) {
      onImageReady(file);
    }
  };

  // SVG polygon coordinates (mapped to 0 0 1000 1000 viewBox)
  const svgPolygonPoints = detectedNormCorners
    ? detectedNormCorners.map(([nx, ny]) => `${nx * 1000},${ny * 1000}`).join(' ')
    : '';

  return (
    <div className="w-full max-w-2xl mx-auto">
      <div className="bg-white rounded-2xl p-4 sm:p-6 border border-brand-border shadow-sm">
        {/* Header bar */}
        <div className="flex items-center justify-between mb-4 pb-3 border-b border-brand-border/60">
          <div className="flex items-center gap-2">
            <Camera className="w-5 h-5 text-brand-golden" />
            <h3 className="font-semibold text-brand-text text-sm">
              Live Document Camera Scanner
            </h3>
          </div>
          <div className="flex items-center gap-2">
            {availableDevices.length > 1 && cameraState === 'active' && (
              <button
                type="button"
                onClick={toggleCameraFacing}
                className="p-1.5 rounded-lg border border-brand-border text-brand-muted hover:text-brand-text hover:bg-brand-bg transition-colors flex items-center gap-1 text-xs"
                title="Flip camera"
              >
                <SwitchCamera className="w-4 h-4 text-brand-golden" />
                <span className="hidden xs:inline text-[11px] font-medium">Flip</span>
              </button>
            )}
            {onCancel && (
              <button
                onClick={() => {
                  stopStream();
                  onCancel();
                }}
                className="p-1.5 text-brand-muted hover:text-brand-text hover:bg-brand-bg rounded-lg transition-colors"
                title="Close camera"
              >
                <X className="w-5 h-5" />
              </button>
            )}
          </div>
        </div>

        {/* Real-time Detection Status Banner */}
        {cameraState === 'active' && (
          <div className="mb-3 flex items-center justify-between px-3 py-2 rounded-xl bg-amber-50/70 border border-brand-border/80 text-xs">
            <div className="flex items-center gap-2">
              {hasValidDetection ? (
                <>
                  <CheckCircle2 className="w-4 h-4 text-emerald-600 flex-shrink-0 animate-bounce" />
                  <span className="font-bold text-emerald-800">
                    4 Corners Detected — Ready to Take Picture!
                  </span>
                </>
              ) : (
                <>
                  <Scan className="w-4 h-4 text-brand-golden animate-pulse flex-shrink-0" />
                  <span className="text-brand-muted">
                    Searching for document... Point camera at bill or passbook.
                  </span>
                </>
              )}
            </div>
            {hasValidDetection && (
              <span className="hidden sm:inline-block px-2 py-0.5 rounded-md bg-emerald-100 text-emerald-800 text-[10px] font-extrabold uppercase">
                Aligned
              </span>
            )}
          </div>
        )}

        {/* Viewport container */}
        <div className="relative rounded-xl overflow-hidden bg-black border border-brand-border min-h-[300px] flex items-center justify-center">
          {cameraState === 'error' && (
            <div className="p-8 text-center text-white max-w-md">
              <div className="w-14 h-14 mx-auto mb-4 bg-amber-500/20 rounded-full flex items-center justify-center text-brand-yellow border border-brand-yellow/40">
                <Smartphone className="w-7 h-7" />
              </div>
              <h4 className="text-base font-semibold mb-2">Camera Access</h4>
              <p className="text-xs text-gray-300 mb-6 leading-relaxed">
                {errorMessage}
              </p>

              {/* Native Mobile Camera Fallback Trigger */}
              <div className="flex flex-col sm:flex-row gap-3 justify-center">
                <button
                  type="button"
                  onClick={() => fileInputRef.current && fileInputRef.current.click()}
                  className="px-5 py-3 bg-brand-yellow hover:bg-brand-golden text-brand-text font-bold text-xs rounded-xl transition-all shadow-md flex items-center justify-center gap-2"
                >
                  <Camera className="w-4 h-4 text-brand-text" />
                  <span>Take Photo with Camera</span>
                </button>
                <button
                  type="button"
                  onClick={() => startCamera()}
                  className="px-4 py-3 bg-white/10 hover:bg-white/20 text-white text-xs font-semibold rounded-xl transition-colors border border-white/20"
                >
                  Retry
                </button>
              </div>
            </div>
          )}

          {cameraState === 'initializing' && (
            <div className="flex flex-col items-center gap-3 text-white py-12 px-4 text-center z-10">
              <RefreshCw className="w-8 h-8 text-brand-yellow animate-spin" />
              <span className="text-sm font-semibold">Starting camera...</span>
              <p className="text-xs text-gray-300 max-w-xs">
                Please allow camera access if prompted by your browser.
              </p>
              <button
                type="button"
                onClick={() => fileInputRef.current && fileInputRef.current.click()}
                className="mt-2 px-4 py-2 bg-white/10 hover:bg-white/20 text-brand-yellow text-xs font-semibold rounded-xl transition-colors border border-brand-yellow/30 flex items-center gap-2"
              >
                <Camera className="w-3.5 h-3.5" />
                <span>Or take photo with phone camera</span>
              </button>
            </div>
          )}

          {/* Clean live camera stream — with real-time tracking overlay */}
          <div className={`relative w-full h-full flex items-center justify-center bg-black ${cameraState === 'active' ? 'block' : 'hidden'}`}>
            <div className="relative inline-block max-w-full">
              <video
                ref={videoRef}
                playsInline
                autoPlay
                muted
                className="w-full h-auto max-h-[55vh] sm:max-h-[60vh] object-contain rounded-xl block mx-auto"
              />

              {/* Real-time Document Boundary SVG Tracking Overlay */}
              {hasValidDetection && detectedNormCorners && (
                <svg
                  viewBox="0 0 1000 1000"
                  className="absolute inset-0 w-full h-full pointer-events-none transition-all duration-150"
                  preserveAspectRatio="none"
                >
                  {/* Glowing Document Polygon */}
                  <polygon
                    points={svgPolygonPoints}
                    fill="rgba(250, 204, 21, 0.22)"
                    stroke="#FACC15"
                    strokeWidth="8"
                    strokeDasharray="16,8"
                  />

                  {/* 4 Corner Tracking Markers */}
                  {detectedNormCorners.map(([nx, ny], idx) => (
                    <g key={idx}>
                      <circle
                        cx={nx * 1000}
                        cy={ny * 1000}
                        r="22"
                        fill="#FACC15"
                        stroke="#1F2937"
                        strokeWidth="5"
                      />
                      <circle
                        cx={nx * 1000}
                        cy={ny * 1000}
                        r="8"
                        fill="#FFFFFF"
                      />
                    </g>
                  ))}
                </svg>
              )}
            </div>
          </div>

          <canvas ref={canvasRef} className="hidden" />

          {/* Hidden native mobile camera input (used only when stream error occurs) */}
          <input
            ref={fileInputRef}
            type="file"
            accept="image/*"
            capture="environment"
            onChange={handleNativeCameraCapture}
            className="hidden"
          />
        </div>

        {/* Controls bar: Gated Capture Button (Enabled ONLY when 4 corners are detected) */}
        {cameraState === 'active' && (
          <div className="mt-5 flex flex-col items-center justify-center gap-2">
            <button
              type="button"
              onClick={handleCapture}
              disabled={!hasValidDetection || isCapturing}
              className={`w-full sm:w-auto px-10 py-4 rounded-full font-black text-sm sm:text-base flex items-center justify-center gap-2.5 transition-all ${
                hasValidDetection
                  ? 'bg-brand-yellow hover:bg-brand-golden text-brand-text shadow-xl hover:shadow-2xl border-2 border-brand-golden active:scale-95 ring-4 ring-brand-yellow/30'
                  : 'bg-gray-200 text-gray-400 border border-gray-300 cursor-not-allowed opacity-60'
              }`}
            >
              {hasValidDetection ? (
                <>
                  <Camera className="w-5 h-5 text-brand-text flex-shrink-0" />
                  <span>Take Picture & Auto-Crop Document</span>
                </>
              ) : (
                <>
                  <Lock className="w-4 h-4 text-gray-400 flex-shrink-0" />
                  <span>Aligning... Detect 4 Corners First</span>
                </>
              )}
            </button>
            <span className="text-[11px] text-brand-muted text-center max-w-sm">
              {hasValidDetection
                ? '✓ 4 corners locked. Tap to take picture — excess background will be cropped out automatically.'
                : 'Hold camera over document. Button unlocks automatically as soon as 4 corners are detected.'}
            </span>
          </div>
        )}
      </div>
    </div>
  );
}