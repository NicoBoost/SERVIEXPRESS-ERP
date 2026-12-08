window.SERVIEXPRESS_DEMO = {
  kpis: [
    { label: "Órdenes de trabajo", value: "24", change: "+3 esta semana", positive: true, icon: "wrench" },
    { label: "Reservas del día", value: "8", change: "2 por confirmar", positive: false, icon: "calendar" },
    { label: "Vehículos en taller", value: "11", change: "4 listos para entrega", positive: true, icon: "car" },
    { label: "Alertas de inventario", value: "5", change: "Repuestos con stock bajo", positive: false, icon: "box" }
  ],
  orders: [
    ["OT-2026-0148", "Tomas Morales", "Toyota Corolla", "Diagnóstico", "En proceso", "info"],
    ["OT-2026-0147", "Camila Soto", "Hyundai Tucson", "Mantención", "Listo", "success"],
    ["OT-2026-0146", "Diego Rojas", "Kia Rio", "Frenos", "A espera", "warning"],
    ["OT-2026-0145", "Valentina Pérez", "Nissan Kicks", "Cambio aceite", "Entregado", "success"]
  ],
  activity: [
    ["OT-2026-0148 inició diagnóstico", "Hace 12 minutos"],
    ["Se recibió repuesto Filtro 4512", "Hace 38 minutos"],
    ["Reserva confirmada para 15:30", "Hace 1 hora"],
    ["OT-2026-0144 fue entregada", "Hace 2 horas"]
  ],
  reservations: [
    ["09:30", "Paula Díaz", "Mantención"],
    ["11:00", "Andrés León", "Revisión"],
    ["15:30", "Marcela Fuentes", "Diagnóstico"]
  ],
  alerts: [
    ["Filtro aceite FH-220", "Stock crítico: 2 unidades"],
    ["Pastillas freno PF-118", "Stock bajo: 4 unidades"],
    ["Aceite 5W-30", "Stock bajo: 6 unidades"]
  ],
  chart: [42, 58, 51, 72, 64, 86, 78]
};
