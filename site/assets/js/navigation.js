(function () {
  const icons = {
    grid: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/></svg>',
    users: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/></svg>',
    car: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M5 17H3v-5l2-5h14l2 5v5h-2"/><circle cx="7" cy="17" r="2"/><circle cx="17" cy="17" r="2"/><path d="M5 12h14"/></svg>',
    calendar: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M16 3v4M8 3v4M3 10h18"/></svg>',
    wrench: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14.7 6.3a4 4 0 0 0-5-5l2.1 2.1-3.5 3.5-2.1-2.1a4 4 0 0 0 5 5l7.1 7.1a2 2 0 0 0 2.8-2.8z"/></svg>',
    box: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 8l-9-5-9 5 9 5 9-5z"/><path d="M3 8v8l9 5 9-5V8M12 13v8"/></svg>',
    cart: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="9" cy="20" r="1"/><circle cx="19" cy="20" r="1"/><path d="M3 4h2l2.5 10h11l2-7H6"/></svg>',
    truck: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="1" y="5" width="15" height="13" rx="1"/><path d="M16 9h4l3 3v6h-7z"/><circle cx="5" cy="18" r="2"/><circle cx="18" cy="18" r="2"/></svg>',
    chart: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 3v18h18M7 16l4-5 3 3 5-7"/></svg>',
    user: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/></svg>',
    settings: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1-1.8 1.8-.1-.1a1.7 1.7 0 0 0-1.9-.3 1.7 1.7 0 0 0-1 1.5V20h-2.5v-.1a1.7 1.7 0 0 0-1-1.5 1.7 1.7 0 0 0-1.9.3l-.1.1L7.7 17l.1-.1A1.7 1.7 0 0 0 8.1 15a1.7 1.7 0 0 0-1.5-1H6.5v-2.5h.1a1.7 1.7 0 0 0 1.5-1 1.7 1.7 0 0 0-.3-1.9l-.1-.1L9.5 6.7l.1.1a1.7 1.7 0 0 0 1.9.3 1.7 1.7 0 0 0 1-1.5V5.5h2.5v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.9-.3l.1-.1L20 8.5l-.1.1a1.7 1.7 0 0 0-.3 1.9 1.7 1.7 0 0 0 1.5 1h.1V14h-.1a1.7 1.7 0 0 0-1.7 1z"/></svg>',
    menu: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 6h16M4 12h16M4 18h16"/></svg>',
    panel: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9 4v16"/></svg>',
    bell: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4"/></svg>'
  };

  const groups = [
    ["GENERAL", [["dashboard.html", "grid", "Dashboard"]]],
    ["OPERACIONES", [["clientes.html", "users", "Clientes"], ["vehiculos.html", "car", "Vehículos"], ["reservas.html", "calendar", "Reservas y agenda"], ["ordenes.html", "wrench", "Órdenes de trabajo"]]],
    ["GESTIÓN", [["inventario.html", "box", "Inventario"], ["compras.html", "cart", "Compras"], ["proveedores.html", "truck", "Proveedores"], ["reportes.html", "chart", "Reportes"]]],
    ["ADMINISTRACIÓN", [["configuracion.html", "settings", "Configuración"]]]
  ];

  const file = location.pathname.split("/").pop() || "index.html";
  let nav = "";
  groups.forEach(([label, links]) => {
    nav += '<div class="nav-group"><div class="nav-label">' + label + '</div>';
    links.forEach(([href, icon, text]) => {
      const active = file === href ? ' active' : "";
      nav += '<a class="nav-link' + active + '" href="' + href + '"' + (active ? ' aria-current="page"' : '') + '>' + icons[icon] + '<span>' + text + '</span></a>';
    });
    nav += "</div>";
  });

  const shell = document.querySelector("[data-app-shell]");
  if (!shell) return;
  const title = shell.dataset.title || "SERVIEXPRESS ERP";
  shell.innerHTML =
    '<a class="skip-link" href="#main-content">Saltar al contenido</a>' +
    '<aside class="sidebar" id="sidebar" aria-label="Navegación principal">' +
      '<a class="brand" href="dashboard.html"><span class="brand-mark" aria-hidden="true">SE</span><span><strong>SERVIEXPRESS</strong><small>ERP Taller mecánico</small></span></a>' +
      '<nav class="nav-scroll">' + nav + '</nav>' +
      '<div class="sidebar-footer"><div class="user-chip"><div class="avatar" aria-hidden="true">AD</div><div><strong>Administrador</strong><small>Sesión demostrativa</small></div></div></div>' +
    '</aside>' +
    '<button class="mobile-backdrop" type="button" aria-label="Cerrar menú"></button>' +
    '<div class="main-shell"><header class="topbar"><div class="topbar-left">' +
      '<button class="icon-button" id="menu-toggle" type="button" aria-controls="sidebar" aria-expanded="false" aria-label="Abrir menú">' + icons.menu + '</button>' +
      '<button class="icon-button" id="collapse-toggle" type="button" aria-label="Contraer menú">' + icons.panel + '</button>' +
      '<h1>' + title + '</h1></div><div class="topbar-actions"><span class="demo-badge">DEMO</span>' +
      '<button class="icon-button" type="button" aria-label="Notificaciones">' + icons.bell + '</button></div></header>' +
      '<main class="main-content" id="main-content"><div id="page-content"></div></main></div>';

  const app = document.querySelector(".app-shell");
  const sidebar = document.getElementById("sidebar");
  const backdrop = document.querySelector(".mobile-backdrop");
  const menu = document.getElementById("menu-toggle");
  const collapse = document.getElementById("collapse-toggle");

  function closeMobile() {
    sidebar.classList.remove("open");
    backdrop.classList.remove("open");
    menu.setAttribute("aria-expanded", "false");
  }
  menu.addEventListener("click", function () {
    if (window.innerWidth <= 900) {
      const open = sidebar.classList.toggle("open");
      backdrop.classList.toggle("open", open);
      menu.setAttribute("aria-expanded", String(open));
    } else {
      app.classList.toggle("sidebar-collapsed");
      collapse.setAttribute("aria-pressed", String(app.classList.contains("sidebar-collapsed")));
    }
  });
  collapse.addEventListener("click", function () {
    app.classList.toggle("sidebar-collapsed");
  });
  backdrop.addEventListener("click", closeMobile);
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") closeMobile();
  });
})();
