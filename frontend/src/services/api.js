import axios from 'axios';

const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_URL || '',
  timeout: 60000, // 60 seconds for OCR & corner detection inference
});

export const scanDocument = async (fileOrBlob, documentType, onUploadProgress, corners = null) => {
  const formData = new FormData();
  const filename = fileOrBlob.name || `camera_scan_${Date.now()}.jpg`;
  formData.append('image', fileOrBlob, filename);
  formData.append('document_type', documentType);
  if (corners && Array.isArray(corners)) {
    formData.append('corners', JSON.stringify(corners));
  }

  const response = await apiClient.post('/api/document-scan', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
    onUploadProgress: (progressEvent) => {
      if (onUploadProgress && progressEvent.total) {
        const percent = Math.round((progressEvent.loaded * 100) / progressEvent.total);
        onUploadProgress(percent);
      }
    },
  });

  return response.data;
};

export const detectCorners = async (fileOrBlob) => {
  const formData = new FormData();
  const filename = fileOrBlob.name || `detect_${Date.now()}.jpg`;
  formData.append('image', fileOrBlob, filename);

  const response = await apiClient.post('/api/detect-corners', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });

  return response.data;
};

export const cropDocument = async (fileOrBlob, corners) => {
  const formData = new FormData();
  const filename = fileOrBlob.name || `crop_${Date.now()}.jpg`;
  formData.append('image', fileOrBlob, filename);
  formData.append('corners', JSON.stringify(corners));

  const response = await apiClient.post('/api/crop-document', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });

  return response.data;
};

export const checkHealth = async () => {
  const response = await apiClient.get('/api/health');
  return response.data;
};

export const getStoredDocuments = async (documentType = null) => {
  const params = documentType ? { document_type: documentType } : {};
  const response = await apiClient.get('/api/documents', { params });
  return response.data;
};

export const getStoredDocument = async (docId) => {
  const response = await apiClient.get(`/api/documents/${docId}`);
  return response.data;
};

export const deleteStoredDocument = async (docId) => {
  const response = await apiClient.delete(`/api/documents/${docId}`);
  return response.data;
};

export const clearAllStoredDocuments = async () => {
  const response = await apiClient.delete('/api/documents');
  return response.data;
};
