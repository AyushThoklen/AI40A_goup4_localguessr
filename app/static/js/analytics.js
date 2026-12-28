(function () {
  const css = getComputedStyle(document.documentElement);
  const accent = css.getPropertyValue('--accent').trim();
  const green = css.getPropertyValue('--accent-2').trim();
  const warn = css.getPropertyValue('--warn').trim();
  const muted = css.getPropertyValue('--muted').trim();
  const line = css.getPropertyValue('--line').trim();

  Chart.defaults.color = muted;
  Chart.defaults.borderColor = line;
  const base = { responsive: true, maintainAspectRatio: false,
                 plugins: { legend: { display: false } } };

  function chart(id, config) { return new Chart(document.getElementById(id), config); }

  fetch(window.ANALYTICS_URL, { credentials: 'same-origin' })
    .then(r => r.json())
    .then(d => {
      if (!d.timeline.labels.length) {
        document.getElementById('charts').style.display = 'none';
        document.getElementById('empty').style.display = 'block';
        return;
      }
      chart('c-scores', { type: 'line', options: base, data: {
        labels: d.timeline.labels,
        datasets: [{ data: d.timeline.scores, borderColor: accent, backgroundColor: accent + '33',
                     fill: true, tension: .3, pointRadius: 4 }] } });

      chart('c-distance', { type: 'line', options: base, data: {
        labels: d.timeline.labels,
        datasets: [{ data: d.timeline.avg_distance, borderColor: warn, tension: .3, pointRadius: 4 }] } });

      chart('c-dist', { type: 'bar', options: base, data: {
        labels: d.distribution.labels,
        datasets: [{ data: d.distribution.counts, backgroundColor: accent }] } });

      chart('c-country', { type: 'bar', data: {
        labels: d.countries.labels,
        datasets: [{ data: d.countries.scores, backgroundColor: green }] },
        options: { ...base, indexAxis: 'y',
          plugins: { legend: { display: false },
            tooltip: { callbacks: { afterLabel: ctx => d.countries.rounds[ctx.dataIndex] + ' rounds' } } } } });
    });
})();
