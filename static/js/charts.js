function initSprintCharts(sprintId) {
  Promise.all([
    fetch(`/sprints/${sprintId}/burndown.json`).then(r => r.json()),
    fetch(`/sprints/${sprintId}/effort.json`).then(r => r.json()),
  ]).then(([burndown, effort]) => {
    renderBurndown(burndown);
    renderEffort(effort);
  });
}

function renderBurndown(data) {
  const ctx = document.getElementById('burndownChart');
  if (!ctx) return;
  if (!data.labels.length) {
    ctx.closest('.chart-card').querySelector('.chart-note').textContent = 'Chart appears once the sprint has started.';
    return;
  }
  new Chart(ctx, {
    type: 'line',
    data: {
      labels: data.labels,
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
          pointRadius: 2,
          borderWidth: 2.5,
          tension: 0.15,
          spanGaps: false,
        },
        {
          label: 'Projected (trend)',
          data: data.prediction,
          borderColor: '#3B6E8F',
          borderDash: [2, 3],
          pointRadius: 0,
          borderWidth: 2,
          tension: 0.15,
        },
      ],
    },
    options: {
      responsive: true,
      plugins: { legend: { display: false } },
      scales: {
        y: { title: { display: true, text: 'Hours remaining' }, beginAtZero: true },
        x: { ticks: { maxRotation: 0, autoSkip: true, maxTicksLimit: 7 } },
      },
    },
  });
}

function renderEffort(data) {
  const ctx = document.getElementById('effortChart');
  if (!ctx) return;
  if (!data.labels.length) {
    ctx.closest('.chart-card').querySelector('.chart-note').textContent = 'Chart appears once the sprint has started.';
    return;
  }
  new Chart(ctx, {
    type: 'line',
    data: {
      labels: data.labels,
      datasets: [
        {
          label: 'Accumulated effort (hrs)',
          data: data.cumulative,
          borderColor: '#EF5A0C',
          backgroundColor: 'rgba(239,90,12,0.12)',
          fill: true,
          pointRadius: 2,
          borderWidth: 2.5,
          tension: 0.15,
        },
      ],
    },
    options: {
      responsive: true,
      plugins: { legend: { display: false } },
      scales: {
        y: { title: { display: true, text: 'Cumulative hours logged' }, beginAtZero: true },
        x: { ticks: { maxRotation: 0, autoSkip: true, maxTicksLimit: 7 } },
      },
    },
  });
}
