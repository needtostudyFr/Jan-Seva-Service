// Admin Control Panel Logic

document.addEventListener('DOMContentLoaded', () => {
  initAdminFilters();
  initAdminSaveButtons();
  renderAdminCategoryChart();
});

function initAdminFilters() {
  const catSel = document.getElementById('admin-filter-category');
  const statSel = document.getElementById('admin-filter-status');
  const searchInp = document.getElementById('admin-search');
  const cards = document.querySelectorAll('.admin-complaint-card');

  function applyFilters() {
    const cat = catSel ? catSel.value : 'All';
    const stat = statSel ? statSel.value : 'All';
    const q = searchInp ? searchInp.value.toLowerCase().trim() : '';

    cards.forEach(card => {
      const cardCat = card.getAttribute('data-category');
      const cardStat = card.getAttribute('data-status');
      const cardSearch = card.getAttribute('data-search') || '';

      const ok = (cat === 'All' || cardCat === cat) &&
                 (stat === 'All' || cardStat === stat) &&
                 (!q || cardSearch.includes(q));
      card.classList.toggle('hidden', !ok);
    });
  }

  if (catSel) catSel.addEventListener('change', applyFilters);
  if (statSel) statSel.addEventListener('change', applyFilters);
  if (searchInp) searchInp.addEventListener('input', applyFilters);
}

// REST API Update: Category, Area Department Office, and Action Stage
function initAdminSaveButtons() {
  document.querySelectorAll('.admin-save-btn').forEach(btn => {
    btn.addEventListener('click', async () => {
      const card = btn.closest('.admin-complaint-card');
      const cid = card.getAttribute('data-id');
      const category = card.querySelector('.admin-category-select').value;
      const office_id = card.querySelector('.admin-office-select').value;
      const status = card.querySelector('.admin-status-select').value;

      const orig = btn.textContent;
      btn.disabled = true;
      btn.textContent = 'Saving...';

      try {
        const resp = await fetch('/api/admin/update-complaint', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ id: cid, category, office_id, status })
        });
        const data = await resp.json();

        if (resp.ok && data.success) {
          showToast(`Updated ${cid}: ${data.category} -> ${data.assigned_office_id} (${data.status})`, 'success');
          setTimeout(() => window.location.reload(), 650);
        } else {
          showToast(data.error || 'Update failed', 'error');
        }
      } catch (err) {
        showToast('Server error updating complaint', 'error');
      } finally {
        btn.disabled = false;
        btn.textContent = orig;
      }
    });
  });
}

// Canvas Horizontal Bar Chart
function renderAdminCategoryChart() {
  const canvas = document.getElementById('admin-chart');
  if (!canvas || !window.ADMIN_CATEGORY_DATA) return;

  const data = window.ADMIN_CATEGORY_DATA;
  const categories = Object.keys(data);
  if (categories.length === 0) return;

  const ctx = canvas.getContext('2d');
  canvas.width = Math.min(650, canvas.parentElement.clientWidth || 600);
  canvas.height = Math.max(200, categories.length * 40 + 30);

  ctx.clearRect(0, 0, canvas.width, canvas.height);

  const maxVal = Math.max(...Object.values(data)) || 1;
  const barHeight = 26;
  const spacing = 12;
  const startX = 150;
  const chartWidth = Math.max(120, canvas.width - startX - 40);

  const colors = ['#2563eb', '#059669', '#d97706', '#7c3aed', '#dc2626', '#0891b2'];

  categories.forEach((cat, idx) => {
    const val = data[cat];
    const y = idx * (barHeight + spacing) + 18;
    const barW = Math.max(8, (val / maxVal) * chartWidth);
    const color = colors[idx % colors.length];

    // Label
    ctx.fillStyle = '#334155';
    ctx.font = '13px Inter, sans-serif';
    ctx.textAlign = 'right';
    ctx.fillText(cat.length > 18 ? cat.substring(0, 18) + '...' : cat, startX - 10, y + 18);

    // Bar
    ctx.fillStyle = color;
    ctx.beginPath();
    if (ctx.roundRect) {
      ctx.roundRect(startX, y, barW, barHeight, 6);
    } else {
      ctx.rect(startX, y, barW, barHeight);
    }
    ctx.fill();

    // Value
    ctx.fillStyle = '#0f172a';
    ctx.font = '600 13px Inter, sans-serif';
    ctx.textAlign = 'left';
    ctx.fillText(val.toString(), startX + barW + 8, y + 18);
  });
}
