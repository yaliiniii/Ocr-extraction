# Smart Document Scanner – Bill and Bank Passbook

A standalone, modern web application for scanning bills, college fee receipts, and bank passbooks. It features deep-learning four-corner boundary detection (DocAligner), perspective rectification (OpenCV), high-accuracy multilingual text recognition (PaddleOCR), and **dynamic key-value field extraction** (e.g. College Name, Student Name, Roll No, Course, Fees Amount, Receipt No, Payment Date) with zero forced empty static cards.

---

## 1. Visual Identity & Tech Stack

### Color Palette
- **Primary Yellow:** `#FACC15`
- **Secondary Golden Yellow:** `#EAB308`
- **Light Yellow Background:** `#FFFBEB`
- **White:** `#FFFFFF`
- **Main Text:** `#1F2937`
- **Secondary Text:** `#6B7280`
- **Border:** `#FDE68A`
- **Success:** `#16A34A`
- **Error:** `#DC2626`

### Architecture & Technologies
- **Frontend:** React 19, Vite 7, Tailwind CSS, Axios, Lucide React
- **Backend:** Python 3.11, FastAPI, Pydantic v2
- **Image Processing & Geometry:** OpenCV (`getPerspectiveTransform`, `warpPerspective`), NumPy
- **Four-Corner Detection:** DocAligner (`docaligner-docsaid`) with geometric contour fallback
- **Text Extraction:** PaddleOCR (`paddleocr` + `paddlepaddle`)
- **Data Identification:** Dynamic Entity & Key-Value Extraction (supports College Fee Receipts, Invoices, Passbooks)

---

## 2. Document Processing Pipeline

```
[Raw Image (Upload / Camera)]
         │
         ▼
[Stage 1: Image Input & EXIF Normalization]
  • Correct EXIF orientation (rotate 90°/180°/270° if required)
  • Validate image dimensions (minimum 80x80px) and file integrity
         │
         ▼
[Stage 2: Image Preprocessing]
  • Aspect-preserving downscaling for fast inference
  • Bilateral filtering & contrast enhancement
         │
         ▼
[Stage 3: Four-Corner Detection (DocAligner)]
  • FastViT ONNX heatmap & regression corner prediction
  • Coordinate remapping back to original image resolution
  • Geometric contour fallback if deep learning confidence is low
         │
         ▼
[Stage 4: Corner Validation & Perspective Transformation]
  • Sort corners into canonical order: [Top-Left, Top-Right, Bottom-Right, Bottom-Left]
  • Quadrilateral validation: convexity check, area threshold (>8%), interior angle limits (35°-155°)
  • cv2.getPerspectiveTransform() + cv2.warpPerspective()
         │
         ▼
[Stage 5: Text Extraction (PaddleOCR)]
  • Extract text regions, bounding boxes, and confidence scores
         │
         ▼
[Stage 6: Dynamic Field Extraction]
  • Detects actual details present on the document without empty static dummy cards:
    - College / Institution / School / Vendor Name
    - Student / Candidate / Customer Name
    - Roll No / Register No / Student ID / Admission No
    - Course / Branch / Department / Semester / Academic Year
    - Fees Amount / Tuition Fee / Total Amount / Paid Amount
    - Receipt No / Bill No / Challan No / Voucher No
    - Payment Date / Bill Date / Payment Mode
    - Discovered Key: Value pairs across all lines
         │
         ▼
[Stage 7: Output & Display]
  • Web UI: Shows ONLY actual details found with editable cards, review badges, and +Add Field
  • Terminal: Pretty-prints clean structured JSON to console
```

---

## 3. Quick Start (Single Command)

```bash
cd "/Users/adminte/project/Ocr extraction"
./start.sh
```

- **Frontend Application:** `http://localhost:5173`
- **Backend API:** `http://localhost:8000`
- **Swagger Documentation:** `http://localhost:8000/docs`

Press `Ctrl+C` in your terminal to cleanly terminate both processes.

---

## 4. Manual Step-by-Step Setup (macOS)

### Step 1: Run the Backend
```bash
cd "/Users/adminte/project/Ocr extraction/backend"
source venv/bin/activate
export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK=True
python app/main.py
```
Backend API will start on `http://localhost:8000`.

### Step 2: Run the Frontend
In another terminal window:
```bash
cd "/Users/adminte/project/Ocr extraction/frontend"
npm run dev
```
Frontend UI will start on `http://localhost:5173`.

---

## 5. Testing & Test Results

Run all test suites:

```bash
export PYTHONPATH="backend:$PYTHONPATH"
backend/venv/bin/pytest backend/tests/ -v
```

### Test Suite Summary:
- `backend/tests/test_college_bill.py`: College fee receipt dynamic extraction (Student Name, College Name, Roll No, Course, Fees Amount, Receipt No, Payment Date, component fees) (1 test passed).
- `backend/tests/test_api_endpoints.py`: End-to-end API integration tests with clean & perspective-distorted sample documents (7 tests passed).
- `backend/tests/test_data_extraction.py`: Bill & Passbook domain extractor unit tests (3 tests passed).
- `backend/tests/test_perspective.py`: Point ordering [TL, TR, BR, BL], angle calculation, convex quadrilateral validation, perspective warp (5 tests passed).
- `backend/tests/test_preprocessing.py`: EXIF rotation, dimension validation, aspect-preserving scaling, bilateral & CLAHE filters (5 tests passed).

**Total: 21 passed in 15.35s (100% pass rate).**
