// Complaint Form Handling with Dual-Model Python Backend Integration

document.addEventListener('DOMContentLoaded', () => {
  initComplaintForm();
  initGPS();
});

let currentPhotoBase64 = null;
let currentCameraStream = null;

function initComplaintForm() {
  const uploadBtn = document.getElementById('upload-btn');
  const photoInput = document.getElementById('photo-input');
  const cameraFallbackInput = document.getElementById('camera-fallback-input');
  const dropZone = document.getElementById('drop-zone');
  const cameraBtn = document.getElementById('camera-btn');
  const closeCameraBtn = document.getElementById('close-camera-btn');
  const captureBtn = document.getElementById('capture-btn');
  const removePhotoBtn = document.getElementById('remove-photo');
  const descriptionInput = document.getElementById('description');
  const submitBtn = document.getElementById('submit-btn');

  if (uploadBtn && photoInput) {
    uploadBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      photoInput.click();
    });
    photoInput.addEventListener('change', (e) => {
      if (e.target.files && e.target.files[0]) {
        handlePhotoFile(e.target.files[0]);
      }
    });
  }

  if (cameraFallbackInput) {
    cameraFallbackInput.addEventListener('change', (e) => {
      if (e.target.files && e.target.files[0]) {
        handlePhotoFile(e.target.files[0]);
      }
    });
  }

  if (dropZone && photoInput) {
    dropZone.addEventListener('click', (e) => {
      if (e.target.closest('button')) return;
      photoInput.click();
    });
  }

  setupDragAndDrop();

  if (cameraBtn) {
    cameraBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      openCameraModal();
    });
  }
  if (closeCameraBtn) closeCameraBtn.addEventListener('click', closeCameraModal);
  if (captureBtn) captureBtn.addEventListener('click', capturePhoto);
  if (removePhotoBtn) removePhotoBtn.addEventListener('click', removePhoto);

  if (descriptionInput) {
    let debounceTimer;
    descriptionInput.addEventListener('input', () => {
      const count = descriptionInput.value.length;
      document.getElementById('char-count').textContent = `${count}/500`;

      clearTimeout(debounceTimer);
      if (count >= 4 || currentPhotoBase64) {
        debounceTimer = setTimeout(triggerPythonClassification, 320);
      } else {
        document.getElementById('ai-preview').classList.add('hidden');
      }
      validateComplaintForm();
    });
  }

  if (submitBtn) {
    submitBtn.addEventListener('click', submitComplaint);
  }

  document.getElementById('close-status-modal-btn')?.addEventListener('click', () => {
    document.getElementById('status-modal').classList.add('hidden');
    window.location.href = '/dashboard';
  });

  document.getElementById('close-duplicate-btn')?.addEventListener('click', () => {
    document.getElementById('duplicate-modal').classList.add('hidden');
  });

  document.getElementById('view-duplicate-btn')?.addEventListener('click', () => {
    const dupId = document.getElementById('duplicate-id').textContent;
    window.location.href = `/track?id=${dupId}`;
  });
}

function setupDragAndDrop() {
  const dropZone = document.getElementById('drop-zone');
  if (!dropZone) return;

  ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(eventName => {
    dropZone.addEventListener(eventName, (e) => e.preventDefault(), false);
  });

  ['dragenter', 'dragover'].forEach(eventName => {
    dropZone.addEventListener(eventName, () => dropZone.classList.add('dragover'), false);
  });

  ['dragleave', 'drop'].forEach(eventName => {
    dropZone.addEventListener(eventName, () => dropZone.classList.remove('dragover'), false);
  });

  dropZone.addEventListener('drop', (e) => {
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handlePhotoFile(e.dataTransfer.files[0]);
    }
  });
}

function compressImageDataUrl(dataUrl, maxDim = 1024) {
  return new Promise((resolve) => {
    const img = new Image();
    img.onload = () => {
      let { width, height } = img;
      if (width <= maxDim && height <= maxDim && dataUrl.length < 400000) {
        resolve(dataUrl);
        return;
      }
      const scale = Math.min(1, maxDim / Math.max(width, height));
      const canvas = document.createElement('canvas');
      canvas.width = Math.round(width * scale);
      canvas.height = Math.round(height * scale);
      const ctx = canvas.getContext('2d');
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
      resolve(canvas.toDataURL('image/jpeg', 0.85));
    };
    img.onerror = () => resolve(dataUrl);
    img.src = dataUrl;
  });
}

function handlePhotoFile(file) {
  if (!file.type.startsWith('image/')) {
    showToast('Please select a valid image file', 'error');
    return;
  }

  const reader = new FileReader();
  reader.onload = async (e) => {
    currentPhotoBase64 = await compressImageDataUrl(e.target.result);

    try {
      const resp = await fetch('/api/check-duplicate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ photo: currentPhotoBase64 })
      });
      const data = await resp.json();

      if (data.is_duplicate) {
        document.getElementById('duplicate-id').textContent = data.existing_id;
        document.getElementById('duplicate-modal').classList.remove('hidden');
        removePhoto();
        return;
      }
    } catch (err) {
      console.warn('Duplicate check error:', err);
    }

    document.getElementById('photo-preview').src = currentPhotoBase64;
    document.getElementById('photo-preview-container').classList.remove('hidden');
    document.getElementById('drop-zone').classList.add('hidden');

    validateComplaintForm();
    triggerPythonClassification();
  };
  reader.readAsDataURL(file);
}

function removePhoto() {
  currentPhotoBase64 = null;
  document.getElementById('photo-preview').src = '';
  document.getElementById('photo-preview-container').classList.add('hidden');
  document.getElementById('drop-zone').classList.remove('hidden');
  document.getElementById('photo-input').value = '';
  const desc = document.getElementById('description').value.trim();
  if (desc.length < 4) {
    document.getElementById('ai-preview').classList.add('hidden');
  } else {
    triggerPythonClassification();
  }
  validateComplaintForm();
}

function openCameraModal() {
  const modal = document.getElementById('camera-modal');
  const video = document.getElementById('camera-video');
  const fallback = document.getElementById('camera-fallback-input');

  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    if (fallback) {
      fallback.click();
    } else {
      showToast('Camera API unavailable in this browser. Please upload a photo.', 'error');
    }
    return;
  }

  modal.classList.remove('hidden');

  navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' } })
    .then(stream => {
      currentCameraStream = stream;
      video.srcObject = stream;
    })
    .catch(() => {
      closeCameraModal();
      if (fallback) {
        showToast('Live camera unavailable — opening device photo capture.', 'info');
        fallback.click();
      } else {
        showToast('Camera access denied or unavailable', 'error');
      }
    });
}

function closeCameraModal() {
  document.getElementById('camera-modal').classList.add('hidden');
  if (currentCameraStream) {
    currentCameraStream.getTracks().forEach(track => track.stop());
    currentCameraStream = null;
  }
}

function capturePhoto() {
  const video = document.getElementById('camera-video');
  const canvas = document.getElementById('camera-canvas');

  if (video && canvas && video.videoWidth) {
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    canvas.getContext('2d').drawImage(video, 0, 0);
    const dataUrl = canvas.toDataURL('image/jpeg');
    closeCameraModal();

    fetch(dataUrl)
      .then(res => res.blob())
      .then(blob => {
        const file = new File([blob], "camera.jpg", { type: "image/jpeg" });
        handlePhotoFile(file);
      });
  }
}

function initGPS() {
  const retryBtn = document.getElementById('gps-retry');
  if (retryBtn) retryBtn.addEventListener('click', detectGPS);
  detectGPS();
}

function detectGPS() {
  const statusEl = document.getElementById('gps-status');
  const addressEl = document.getElementById('gps-address');
  const latEl = document.getElementById('gps-lat');
  const lngEl = document.getElementById('gps-lng');

  statusEl.textContent = 'Detecting GPS location...';
  statusEl.style.color = 'var(--color-primary)';
  addressEl.textContent = '';

  if (!navigator.geolocation) {
    statusEl.textContent = 'Geolocation not supported';
    statusEl.style.color = '#ef4444';
    return;
  }

  navigator.geolocation.getCurrentPosition(
    async (pos) => {
      const lat = pos.coords.latitude;
      const lng = pos.coords.longitude;
      latEl.value = lat;
      lngEl.value = lng;

      statusEl.textContent = 'Location Auto-Detected';
      statusEl.style.color = 'var(--color-secondary)';

      try {
        const resp = await fetch(`https://nominatim.openstreetmap.org/reverse?format=json&lat=${lat}&lon=${lng}`);
        const data = await resp.json();
        addressEl.textContent = data.display_name || `${lat.toFixed(4)}, ${lng.toFixed(4)}`;
      } catch (err) {
        addressEl.textContent = `Coordinates: ${lat.toFixed(4)}, ${lng.toFixed(4)}`;
      }

      validateComplaintForm();
    },
    () => {
      statusEl.textContent = 'Defaulting to Local Region (Durg - Bhilai)';
      addressEl.textContent = 'G.E. Road, Supela, Bhilai, District Durg, Chhattisgarh';
      latEl.value = 21.1938;
      lngEl.value = 81.3509;
      validateComplaintForm();
    },
    { timeout: 8000 }
  );
}

// Dual-Model Classification Trigger (Image vs Description Confidence Arbitration)
async function triggerPythonClassification() {
  const desc = document.getElementById('description').value.trim();
  if (desc.length < 4 && !currentPhotoBase64) return;

  try {
    const resp = await fetch('/api/classify', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ description: desc, photo: currentPhotoBase64 || '' })
    });
    const res = await resp.json();

    document.getElementById('detected-category').textContent = res.category;
    document.getElementById('detected-dept').textContent = `Assigned Dept: ${res.dept}`;
    document.getElementById('detected-confidence').textContent = `Final Confidence: ${Math.round(res.confidence * 100)}%`;

    const sourceEl = document.getElementById('detected-source');
    const sourceLabels = {
      image_model: 'Selected: Image Model (Higher Confidence)',
      nlp_model: 'Selected: Description NLP Model (Higher Confidence)',
      combined_agreement: 'Selected: Image + Description Agreement',
      fallback: 'General Routing'
    };
    if (sourceEl) {
      sourceEl.textContent = sourceLabels[res.source] || '';
    }

    const cmpEl = document.getElementById('model-comparison');
    if (cmpEl) {
      const parts = [];
      if (res.image_prediction) {
        parts.push(`Image Model: ${res.image_prediction.category} (${Math.round(res.image_prediction.confidence * 100)}%)`);
      }
      if (res.text_prediction && res.text_prediction.category !== 'Other') {
        parts.push(`Description NLP: ${res.text_prediction.category} (${Math.round(res.text_prediction.confidence * 100)}%)`);
      }
      cmpEl.textContent = parts.join('  |  ');
      cmpEl.classList.toggle('hidden', parts.length === 0);
    }

    document.getElementById('ai-preview').classList.remove('hidden');
  } catch (err) {
    console.warn('AI classification fetch error:', err);
  }
}

function validateComplaintForm() {
  const desc = document.getElementById('description').value.trim();
  const hintEl = document.getElementById('form-hint');

  const isValid = Boolean(currentPhotoBase64) || desc.length >= 4;
  if (hintEl) {
    hintEl.classList.toggle('hidden', isValid);
  }
  return isValid;
}

async function parseJsonSafe(resp) {
  const text = await resp.text();
  try {
    return JSON.parse(text);
  } catch (e) {
    return { error: `Unexpected server response (${resp.status})` };
  }
}

async function submitComplaint() {
  if (!validateComplaintForm()) {
    showToast('Please upload a photo or describe the issue (at least 4 characters).', 'error');
    document.getElementById('description')?.focus();
    return;
  }

  const submitBtn = document.getElementById('submit-btn');
  submitBtn.disabled = true;
  submitBtn.textContent = 'Submitting to Server...';

  const cityArea = document.getElementById('city-area-select')?.value || '';
  const payload = {
    description: document.getElementById('description').value.trim(),
    photo: currentPhotoBase64 || '',
    lat: parseFloat(document.getElementById('gps-lat').value) || 21.1938,
    lng: parseFloat(document.getElementById('gps-lng').value) || 81.3509,
    city_area: cityArea,
    address: document.getElementById('gps-address').textContent || (cityArea || 'Durg - Bhilai, Chhattisgarh')
  };

  try {
    const resp = await fetch('/api/complaint/submit', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });

    const data = await parseJsonSafe(resp);

    if (resp.status === 409 && data.is_duplicate) {
      document.getElementById('duplicate-id').textContent = data.existing_id;
      document.getElementById('duplicate-modal').classList.remove('hidden');
      submitBtn.disabled = false;
      submitBtn.textContent = 'Submit Complaint';
      return;
    }

    if (!resp.ok || !data.success) {
      showToast(data.error || 'Submission failed', 'error');
      submitBtn.disabled = false;
      submitBtn.textContent = 'Submit Complaint';
      return;
    }

    const c = data.complaint;
    document.getElementById('status-complaint-id').textContent = c.id;
    document.getElementById('status-category').textContent = `${c.category} (${Math.round((c.confidence || 0) * 100)}% confidence)`;
    document.getElementById('status-dept').textContent = c.assigned_area ? `${c.assigned_dept} — ${c.assigned_area} (${c.assigned_office_id})` : c.assigned_dept;
    document.getElementById('status-address').textContent = c.address;

    const timeline = document.getElementById('status-timeline');
    timeline.innerHTML = '';
    const steps = ['Submitted', 'Assigned', 'Under Review', 'In Progress', 'Resolved', 'Closed'];

    steps.forEach(step => {
      const stepEl = document.createElement('div');
      const isActive = (step === 'Submitted');
      stepEl.className = `timeline-step ${isActive ? 'active' : ''}`;
      stepEl.innerHTML = `
        <div class="step-circle"></div>
        <div>
          <div class="step-title">${step}</div>
          ${isActive ? `<div class="step-time">Just Now</div>` : ''}
        </div>
      `;
      timeline.appendChild(stepEl);
    });

    document.getElementById('status-modal').classList.remove('hidden');
    showToast('Complaint registered successfully!', 'success');

  } catch (err) {
    showToast('Server connection error. Please try again.', 'error');
    submitBtn.disabled = false;
    submitBtn.textContent = 'Submit Complaint';
  }
}
