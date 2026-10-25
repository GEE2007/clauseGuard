import React, { useState } from 'react';

/**
 * DropZone Component
 * Redesigned with legal-tech aesthetics:
 * Subtle borders, refined typography, and clean SVG document iconography.
 */
const MAX_FILE_SIZE_BYTES = 20 * 1024 * 1024; // 20 MiB

function DropZone({ selectedFile, onFileSelect, onError, disabled }) {
  const [isDragOver, setIsDragOver] = useState(false);

  const validateFile = (file) => {
    if (!file) return false;

    const isPdfExt = file.name && file.name.toLowerCase().endsWith('.pdf');
    const isPdfMime = !file.type || file.type === 'application/pdf';

    if (!isPdfExt || !isPdfMime) {
      const msg = 'Invalid file format. Please upload a standard PDF document (.pdf).';
      if (onError) onError(msg);
      return false;
    }

    if (file.size === 0) {
      const msg = 'The selected file is empty (0 bytes). Please upload a valid contract PDF.';
      if (onError) onError(msg);
      return false;
    }

    if (file.size > MAX_FILE_SIZE_BYTES) {
      const sizeMB = (file.size / (1024 * 1024)).toFixed(1);
      const msg = `The selected file (${sizeMB}MB) exceeds the maximum allowed size of 20MB. Please upload a smaller contract PDF.`;
      if (onError) onError(msg);
      return false;
    }

    if (onError) onError(null);
    return true;
  };

  const handleDragOver = (e) => {
    e.preventDefault();
    if (!disabled) {
      setIsDragOver(true);
    }
  };

  const handleDragLeave = (e) => {
    e.preventDefault();
    setIsDragOver(false);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setIsDragOver(false);
    if (disabled) return;

    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      const droppedFile = e.dataTransfer.files[0];
      if (validateFile(droppedFile)) {
        onFileSelect(droppedFile);
      }
    }
  };

  const handleFileInputChange = (e) => {
    if (e.target.files && e.target.files.length > 0) {
      const chosenFile = e.target.files[0];
      if (validateFile(chosenFile)) {
        onFileSelect(chosenFile);
      }
      e.target.value = '';
    }
  };

  return (
    <div
      className={`dropzone-container ${isDragOver ? 'dropzone-active' : ''} ${disabled ? 'dropzone-disabled' : ''}`}
      onDragOver={handleDragOver}
      onDragLeave={handleDragLeave}
      onDrop={handleDrop}
    >
      <input
        type="file"
        id="pdf-upload"
        accept="application/pdf,.pdf"
        onChange={handleFileInputChange}
        disabled={disabled}
        className="file-input-hidden"
      />

      <div className="dropzone-inner">
        <div className="dropzone-icon-wrap">
          <svg className="doc-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
            <path d="M14 2H6C5.46957 2 4.96086 2.21071 4.58579 2.58579C4.21071 2.96086 4 3.46957 4 4V20C4 20.5304 4.21071 21.0391 4.58579 21.4142C4.96086 21.7893 5.46957 22 6 22H18C18.5304 22 19.0391 21.7893 19.4142 21.4142C19.7893 21.0391 20 20.5304 20 20V8L14 2Z" />
            <path d="M14 2V8H20" />
            <path d="M16 13H8" />
            <path d="M16 17H8" />
            <path d="M10 9H8" />
          </svg>
        </div>

        {selectedFile ? (
          <div className="selected-file-card">
            <div className="file-meta">
              <span className="file-badge">PDF Document Loaded</span>
              <p className="file-name">{selectedFile.name}</p>
              <span className="file-size">
                {selectedFile.size < 1024 * 1024
                  ? `${(selectedFile.size / 1024).toFixed(1)} KB`
                  : `${(selectedFile.size / (1024 * 1024)).toFixed(2)} MB`}
              </span>
            </div>
            <label htmlFor="pdf-upload" className="change-file-action">
              Replace file
            </label>
          </div>
        ) : (
          <div className="dropzone-prompt">
            <p className="dropzone-heading">
              Select or drop your contract PDF
            </p>
            <p className="dropzone-sub">
              Drag file here, or{' '}
              <label htmlFor="pdf-upload" className="browse-trigger">
                browse filesystem
              </label>
            </p>
            <span className="file-format-spec">Standard text-based PDF • Max 20MB</span>
          </div>
        )}
      </div>
    </div>
  );
}

export default DropZone;
