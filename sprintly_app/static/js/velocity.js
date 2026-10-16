// Velocity chart on the board page (FS2101-160).
// Bars: hours planned vs hours finished in each of the last completed sprints.
// Line: the average of the finished hours. Every failure shows a plain sentence, never a blank box.
(function () {
  function init() {
    var card = document.getElementById('velocityCard');
    if (!card) return;
    var wrap = card.querySelector('.velocity-wrap');
    var note = document.getElementById('velocityNote');
    var average = document.getElementById('velocityAverage');

    function message(text) {                       // text is always one of our own fixed sentences
      wrap.innerHTML = '<p class="chart-error" role="status">' + text + '</p>';
    }

    function addRow(body, cells) {
      var tr = document.createElement('tr');
      cells.forEach(function (value) {
        var td = document.createElement('td');
        td.textContent = value;               // sprint names are typed by users: textContent, never innerHTML
        tr.appendChild(td);
      });
      body.appendChild(tr);
    }

    function fillTable(sprints) {
      var body = document.getElementById('velocityRows');
      if (!body) return;
      sprints.forEach(function (s) {
        addRow(body, [s.name, s.planned + ' h', s.completed + ' h', String(s.tasks_done)]);
      });
      document.getElementById('velocityData').hidden = false;
    }

    fetch(card.dataset.url, { headers: { 'Accept': 'application/json' } })
      .then(function (response) {
        if (!response.ok) throw new Error('bad status');
        return response.json();
      })
      .then(function (data) {
        var sprints = data.sprints || [];
        if (!sprints.length) {
          message('No completed sprints yet. Velocity appears once your first sprint is completed.');
          return;
        }
        var summary = 'Average: ' + data.average + ' h finished per sprint over the last ' + sprints.length +
          (sprints.length === 1 ? ' completed sprint.' : ' completed sprints.');
        average.textContent = data.average + ' h average';
        note.textContent = summary;
        fillTable(sprints);
        if (typeof Chart === 'undefined') {
          message('The chart could not load, but the numbers are in the table below.');
          return;
        }
        var canvas = document.getElementById('velocityChart');
        canvas.setAttribute('aria-label', 'Velocity chart. ' + summary);
        new Chart(canvas, {
          type: 'bar',
          data: {
            labels: sprints.map(function (s) { return s.name; }),
            datasets: [
              { label: 'Planned (h)', data: sprints.map(function (s) { return s.planned; }), backgroundColor: '#B9AFA5' },
              { label: 'Finished (h)', data: sprints.map(function (s) { return s.completed; }), backgroundColor: '#EF5A0C' },
              { type: 'line', label: 'Average finished (h)', data: sprints.map(function () { return data.average; }),
                borderColor: '#3B6E8F', borderDash: [5, 4], borderWidth: 2.5, pointRadius: 0, fill: false },
            ],
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: true, position: 'bottom' } },
            scales: { y: { beginAtZero: true, title: { display: true, text: 'Hours' } } },
          },
        });
      })
      .catch(function () {
        message('The velocity data could not be loaded. Please refresh the page.');
      });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
