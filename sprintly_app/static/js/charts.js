function initSprintCharts(sprintId) {
  Promise.all([
    fetch(`/sprints/${sprintId}/burndown.json`).then(r => r.json()),
    fetch(`/sprints/${sprintId}/effort.json`).then(r => r.json()),
  ]).then(([burndown, effort]) => {
    renderBurndown(burndown);
    renderEffort(effort);
  });
}

// Chart x-values are "hours since sprint start" (a plain number), so
// axis ticks are converted back to a real date using the sprint's start
// timestamp, sent alongside the data. Dates are always shown in Kuala Lumpur time.
function formatHoursAsDate(startIso, hoursSinceStart) {
  const start = new Date(startIso);
  const d = new Date(start.getTime() + hoursSinceStart * 3600000);
  return d.toLocaleDateString(undefined, { month: 'short', day: 'numeric', timeZone: 'Asia/Kuala_Lumpur' });
}

function showEmptyNote(canvas) {
  const note = canvas.closest('.chart-card, .chart-card-large')?.querySelector('.chart-note');
  if (note) note.textContent = 'Chart appears once the sprint has started.';
}

function renderBurndown(data) {
  const ctx = document.getElementById('burndownChart');
  if (!ctx) return;
  if (!data.start_iso) { showEmptyNote(ctx); return; }
  const startIso = data.start_iso;

  new Chart(ctx, {
    type: 'line',
    data: {
      datasets: [
        {
          label: 'Ideal',
          data: data.ideal,
          borderColor: '#B9AFA5',
          borderDash: [5, 4],
          pointRadius: 0,
          borderWidth: 2,
          tension: 0,
        },
        {
          label: 'Actual remaining',
          data: data.actual,
          borderColor: '#EF5A0C',
          backgroundColor: 'rgba(239,90,12,0.08)',
          fill: true,
          pointRadius: 3,
          borderWidth: 2.5,
          tension: 0,
        },
        {
          label: 'Forecast',
          data: data.forecast,
          borderColor: '#3B6E8F',
          borderDash: [4, 3],
          pointRadius: 0,
          borderWidth: 2.5,
          tension: 0,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        y: { title: { display: true, text: 'Hours remaining' }, beginAtZero: true },
        x: {
          type: 'linear',
          ticks: { callback: (value) => formatHoursAsDate(startIso, value), maxTicksLimit: 7 },
        },
      },
    },
  });
}

function renderEffort(data) {
  const ctx = document.getElementById('effortChart');
  if (!ctx) return;
  if (!data.start_iso) { showEmptyNote(ctx); return; }
  const startIso = data.start_iso;

  new Chart(ctx, {
    type: 'line',
    data: {
      datasets: [
        {
          label: 'Accumulated effort (hrs)',
          data: data.cumulative,
          borderColor: '#EF5A0C',
          backgroundColor: 'rgba(239,90,12,0.12)',
          fill: true,
          pointRadius: 3,
          borderWidth: 2.5,
          tension: 0,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        y: { title: { display: true, text: 'Cumulative hours logged' }, beginAtZero: true },
        x: {
          type: 'linear',
          ticks: { callback: (value) => formatHoursAsDate(startIso, value), maxTicksLimit: 7 },
        },
      },
    },
  });
}
