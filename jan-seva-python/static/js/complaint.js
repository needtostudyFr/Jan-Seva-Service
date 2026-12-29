// Complaint Form Handling — Photo Upload, Camera, GPS, AI Preview & Submit

document.addEventListener('DOMContentLoaded', () => {
  initComplaintForm();
  initGPS();
});

let currentPhotoBase64 = null;
let currentCameraStream = null;

async function postJson(url, payload) {
  const resp = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  });
  const text = await resp.text();
  let data;
  try {
    data = JSON.parse(text);
  } catch {
    data = { error: `Unexpected server response (${resp.status})` };
  }
  return { ok: resp.ok, status: resp.status, data };
}

function initComplaintForm() {
  const photoInput = document.getElementById('photo-input');
  const fallbackInput = document.getElementById('camera-fallback-input');
  const dropZone = document.getElementById('drop-zone');
  const descInput = document.getElementById('description');

  // Upload & Drag/Drop
  document.getElementById('upload-btn')?.addEventListener('click', (e) => {
    e.stopPropagation();
    photoInput?.click();
  });
  dropZone?.addEventListener('click', (e) => {
    if (!e.target.closest('button')) photoInput?.click();
  });
  photoInput?.addEventListener('change', (e) => e.target.files?.[0] && handlePhotoFile(e.target.files[0]));
  fallbackInput?.addEventListener('change', (e) => e.target.files?.[0] && handlePhotoFile(e.target.files[0]));
  setupDragAndDrop(dropZone);

  // Camera
  document.getElementById('camera-btn')?.addEventListener('click', (e) => {
    e.stopPropagation();
    openCameraModal();
  });
  document.getElementById('close-camera-btn')?.addEventListener('click', closeCameraModal);
  document.getElementById('capture-btn')?.addEventListener('click', capturePhoto);
  document.getElementById('remove-photo')?.addEventListener('click', removePhoto);

  // Description live AI preview
  let timer;
  descInput?.addEventListener('input', () => {
    const count = descInput.value.length;
    document.getElementById('char-count').textContent = `${count}/500`;
    clearTimeout(timer);
    if (count >= 4 || currentPhotoBase64) {
      timer = setTimeout(triggerPythonClassification, 320);
    } else {
      document.getElementById('ai-preview').classList.add('hidden');
    }
    validateComplaintForm();
  });

  // Submit & Modals
  document.getElementById('submit-btn')?.addEventListener('click', submitComplaint);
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

function setupDragAndDrop(dropZone) {
  if (!dropZone) return;
  ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(ev =>
    dropZone.addEventListener(ev, (e) => e.preventDefault(), false)
  );
  ['dragenter', 'dragover'].forEach(ev =>
    dropZone.addEventListener(ev, () => dropZone.classList.add('dragover'), false)
  );
  ['dragleave', 'drop'].forEach(ev =>
    dropZone.addEventListener(ev, () => dropZone.classList.remove('dragover'), false)
  );
  dropZone.addEventListener('drop', (e) => {
    if (e.dataTransfer.files?.[0]) handlePhotoFile(e.dataTransfer.files[0]);
  });
}

function compressImage(dataUrl, maxDim = 1024) {
  return new Promise((resolve) => {
    const img = new Image();
    img.onload = () => {
      if (img.width <= maxDim && img.height <= maxDim && dataUrl.length < 400000) {
        return resolve(dataUrl);
      }
      const scale = Math.min(1, maxDim / Math.max(img.width, img.height));
      const canvas = document.createElement('canvas');
      canvas.width = Math.round(img.width * scale);
      canvas.height = Math.round(img.height * scale);
      canvas.getContext('2d').drawImage(img, 0, 0, canvas.width, canvas.height);
      resolve(canvas.toDataURL('image/jpeg', 0.85));
    };
    img.onerror = () => resolve(dataUrl);
    img.src = dataUrl;
  });
}

function handlePhotoFile(file) {
  if (!file.type.startsWith('image/')) {
    return showToast('Please select a valid image file', 'error');
  }

  const reader = new FileReader();
  reader.onload = async (e) => {
    currentPhotoBase64 = await compressImage(e.target.result);

    try {
      const { data } = await postJson('/api/check-duplicate', { photo: currentPhotoBase64 });
      if (data.is_duplicate) {
        document.getElementById('duplicate-id').textContent = data.existing_id;
        document.getElementById('duplicate-modal').classList.remove('hidden');
        return removePhoto();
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
  if (document.getElementById('description').value.trim().length < 4) {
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

  if (!navigator.mediaDevices?.getUserMedia) {
    return fallback ? fallback.click() : showToast('Camera unavailable. Please upload a photo.', 'error');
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
  if (!video || !canvas || !video.videoWidth) return;

  canvas.width = video.videoWidth;
  canvas.height = video.videoHeight;
  canvas.getContext('2d').drawImage(video, 0, 0);
  const dataUrl = canvas.toDataURL('image/jpeg');
  closeCameraModal();

  fetch(dataUrl)
    .then(res => res.blob())
    .then(blob => handlePhotoFile(new File([blob], 'camera.jpg', { type: 'image/jpeg' })));
}

function initGPS() {
  document.getElementById('gps-retry')?.addEventListener('click', detectGPS);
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
    statusEl.style.color = 'var(--color-danger)';
    return;
  }

  navigator.geolocation.getCurrentPosition(
    async (pos) => {
      const { latitude: lat, longitude: lng } = pos.coords;
      latEl.value = lat;
      lngEl.value = lng;
      statusEl.textContent = 'Location Auto-Detected';
      statusEl.style.color = 'var(--color-secondary)';

      try {
        const resp = await fetch(`https://nominatim.openstreetmap.org/reverse?format=json&lat=${lat}&lon=${lng}`);
        const data = await resp.json();
        addressEl.textContent = data.display_name || `${lat.toFixed(4)}, ${lng.toFixed(4)}`;
      } catch {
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

async function triggerPythonClassification() {
  const desc = document.getElementById('description').value.trim();
  if (desc.length < 4 && !currentPhotoBase64) return;

  try {
    const { data: res } = await postJson('/api/classify', { description: desc, photo: currentPhotoBase64 || '' });
    if (!res.category) return;

    document.getElementById('detected-category').textContent = res.category;
    document.getElementById('detected-dept').textContent = `Assigned Dept: ${res.dept}`;
    document.getElementById('ai-preview').classList.remove('hidden');
  } catch (err) {
    console.warn('AI classification error:', err);
  }
}

function validateComplaintForm() {
  const desc = document.getElementById('description').value.trim();
  const isValid = Boolean(currentPhotoBase64) || desc.length >= 4;
  document.getElementById('form-hint')?.classList.toggle('hidden', isValid);
  return isValid;
}

async function submitComplaint() {
  if (!validateComplaintForm()) {
    showToast('Please upload a photo or describe the issue (at least 4 characters).', 'error');
    return document.getElementById('description')?.focus();
  }

  const submitBtn = document.getElementById('submit-btn');
  submitBtn.disabled = true;
  submitBtn.textContent = 'Submitting to Server...';

  const payload = {
    description: document.getElementById('description').value.trim(),
    photo: currentPhotoBase64 || '',
    lat: parseFloat(document.getElementById('gps-lat').value) || 21.1938,
    lng: parseFloat(document.getElementById('gps-lng').value) || 81.3509,
    address: document.getElementById('gps-address').textContent || 'Durg - Bhilai, Chhattisgarh'
  };

  try {
    const { ok, status, data } = await postJson('/api/complaint/submit', payload);

    if (status === 409 && data.is_duplicate) {
      document.getElementById('duplicate-id').textContent = data.existing_id;
      document.getElementById('duplicate-modal').classList.remove('hidden');
      submitBtn.disabled = false;
      submitBtn.textContent = 'Submit Complaint';
      return;
    }

    if (!ok || !data.success) {
      showToast(data.error || 'Submission failed', 'error');
      submitBtn.disabled = false;
      submitBtn.textContent = 'Submit Complaint';
      return;
    }

    const c = data.complaint;
    document.getElementById('status-complaint-id').textContent = c.id;
    document.getElementById('status-category').textContent = c.category;
    document.getElementById('status-dept').textContent = c.assigned_area ? `${c.assigned_dept} — ${c.assigned_area} (${c.assigned_office_id})` : c.assigned_dept;
    document.getElementById('status-address').textContent = c.address;

    const timeline = document.getElementById('status-timeline');
    timeline.innerHTML = ['Submitted', 'Assigned', 'Under Review', 'In Progress', 'Resolved', 'Closed']
      .map((step) => `
        <div class="timeline-step ${step === 'Submitted' ? 'active' : ''}">
          <div class="step-circle"></div>
          <div>
            <div class="step-title">${step}</div>
            ${step === 'Submitted' ? '<div class="step-time">Just Now</div>' : ''}
          </div>
        </div>
      `).join('');

    document.getElementById('status-modal').classList.remove('hidden');
    showToast('Complaint registered successfully!', 'success');
  } catch (err) {
    showToast('Server connection error. Please try again.', 'error');
    submitBtn.disabled = false;
    submitBtn.textContent = 'Submit Complaint';
  }
}
