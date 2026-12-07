document.querySelectorAll('.delete-form').forEach(form => form.addEventListener('submit', event => {
  if (!confirm('Delete this transaction permanently?')) event.preventDefault();
}));
const data = JSON.parse(document.getElementById('chart-data').textContent);
if (typeof Chart !== 'undefined') {
  const colors = ['#217367','#e7ad56','#7395bf','#a890b6','#d47b6b','#83a970','#b8a56c','#698b99','#c88ea7','#888888'];
  if (document.getElementById('categoryChart')) new Chart(document.getElementById('categoryChart'), {
    type: 'doughnut', data: {labels: Object.keys(data.categories), datasets: [{data: Object.values(data.categories).map(x => x / 100), backgroundColor: colors, borderWidth: 3}]},
    options: {maintainAspectRatio: false, plugins: {legend: {position: 'right'}}}
  });
  if (document.getElementById('trendChart')) new Chart(document.getElementById('trendChart'), {
    type: 'line', data: {labels: Object.keys(data.trends), datasets: [{label: 'Expenses (INR)', data: Object.values(data.trends).map(x => x / 100), borderColor: '#217367', backgroundColor: '#21736718', fill: true, tension: .25}]},
    options: {maintainAspectRatio: false, scales: {y: {beginAtZero: true}}, plugins: {legend: {display: false}}}
  });
}
