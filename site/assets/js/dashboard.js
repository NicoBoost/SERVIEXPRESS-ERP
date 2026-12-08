(function () {
  const data = window.SERVIEXPRESS_DEMO;
  const page = document.getElementById("page-content");
  if (!page || !data) return;
  const icons = {
    wrench: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14.7 6.3a4 4 0 0 0-5-5l2.1 2.1-3.5 3.5-2.1-2.1a4 4 0 0 0 5 5l7.1 7.1a2 2 0 0 0 2.8-2.8z"/></svg>',
    calendar: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M16 3v4M8 3v4M3 10h18"/></svg>',
    car: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M5 17H3v-5l2-5h14l2 5v5h-2"/><circle cx="7" cy="17" r="2"/><circle cx="17" cy="17" r="2"/></svg>',
    box: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 8l-9-5-9 5 9 5 9-5z"/><path d="M3 8v8l9 5 9-5V8"/></svg>'
  };
  let kpis = "";
  data.kpis.forEach(function (kpi) {
    kpis += '<article class="card kpi-card"><div class="kpi-label">' + kpi.label + '</div><div class="kpi-value">' + kpi.value + '</div><div class="kpi-change ' + (kpi.positive ? "positive" : "") + '">' + kpi.change + '</div><div class="kpi-icon">' + icons[kpi.icon] + '</div></article>';
  });
  let orders = "";
  data.orders.forEach(function (order) {
    const cls = order[5] === "success" ? "status-success" : order[5] === "warning" ? "status-warning" : "status-info";
    orders += '<tr><td><strong>' + order[0] + '</strong></td><td>' + order[1] + '</td><td>' + order[2] + '</td><td>' + order[3] + '</td><td><span class="status ' + cls + '">' + order[4] + '</span></td></tr>';
  });
  let activity = "";
  data.activity.forEach(function (item) {
    activity += '<div class="list-item"><div class="list-item-icon">' + icons.wrench + '</div><div class="list-item-copy"><strong>' + item[0] + '</strong><span>' + item[1] + '</span></div></div>';
  });
  let reservations = "";
  data.reservations.forEach(function (item) {
    reservations += '<div class="list-item"><div class="list-item-icon">' + icons.calendar + '</div><div class="list-item-copy"><strong>' + item[0] + ' · ' + item[1] + '</strong><span>' + item[2] + '</span></div></div>';
  });
  let alerts = "";
  data.alerts.forEach(function (item) {
    alerts += '<div class="list-item"><div class="list-item-icon">' + icons.box + '</div><div class="list-item-copy"><strong>' + item[0] + '</strong><span>' + item[1] + '</span></div></div>';
  });
  let bars = "";
  data.chart.forEach(function (height, index) {
    bars += '<div class="bar ' + (index === data.chart.length - 1 ? "active" : "") + '" style="height:' + height + '%" title="' + height + ' operaciones"></div>';
  });

  page.innerHTML =
    '<div class="page-heading"><div><h2>Resumen operativo</h2><p>Vista demostrativa de operaciones del taller.</p></div><a class="btn btn-primary" href="ordenes.html">Nueva orden</a></div>' +
    '<section class="kpi-grid" aria-label="Indicadores principales">' + kpis + '</section>' +
    '<section class="dashboard-grid"><div class="side-stack"><article class="card"><div class="card-header"><h3>Órdenes recientes</h3><a href="ordenes.html" class="btn btn-secondary">Ver todas</a></div><div class="table-wrap"><table><thead><tr><th>Orden</th><th>Cliente</th><th>Vehículo</th><th>Servicio</th><th>Estado</th></tr></thead><tbody>' + orders + '</tbody></table></div></article>' +
    '<article class="card"><div class="card-header"><h3>Actividad semanal</h3><span class="status status-info">Órdenes completadas</span></div><div class="card-body"><div class="chart" aria-label="Gráfico de actividad semanal">' + bars + '</div><div class="chart-labels"><span>Lun</span><span>Mar</span><span>Mié</span><span>Jue</span><span>Vie</span><span>Sáb</span><span>Dom</span></div></div></article></div>' +
    '<div class="side-stack"><article class="card"><div class="card-header"><h3>Actividad del sistema</h3></div><div class="card-body">' + activity + '</div></article>' +
    '<article class="card"><div class="card-header"><h3>Agenda de hoy</h3><a href="reservas.html">Ver agenda</a></div><div class="card-body">' + reservations + '</div></article>' +
    '<article class="card"><div class="card-header"><h3>Alertas de inventario</h3></div><div class="card-body">' + alerts + '</div></article></div></section>';
})();
