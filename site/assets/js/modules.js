(function () {
  const page = document.getElementById("page-content");
  const shell = document.querySelector("[data-app-shell]");
  if (!page || !shell) return;
  const moduleName = shell.dataset.module;
  const modules = {
    clientes: { title:"Clientes", action:"Nuevo cliente", fields:["RUT","Cliente","Teléfono","Estado"], rows:[["12.345.678-9","Tomas Morales","+56 9 8123 4567","Activo"],["18.765.432-1","Camila Soto","+56 9 7654 3210","Activo"],["9.876.543-2","Diego Rojas","+56 9 6543 2109","Inactivo"]] },
    vehiculos: { title:"Vehículos", action:"Nuevo vehículo", fields:["Patente","Marca","Modelo","Estado"], rows:[["AB-CD-12","Toyota","Corolla","En taller"],["EF-GH-34","Hyundai","Tucson","Disponible"],["IJ-KL-56","Kia","Rio","Reservado"]] },
    reservas: { title:"Reservas y agenda", action:"Nueva reserva", fields:["Hora","Cliente","Vehículo","Servicio","Estado"], rows:[["09:30","Paula Díaz","AB-CD-12","Mantención","Confirmada"],["11:00","Andrés León","EF-GH-34","Revisión","Pendiente"],["15:30","Marcela Fuentes","IJ-KL-56","Diagnóstico","Confirmada"]] },
    ordenes: { title:"Órdenes de trabajo", action:"Nueva orden", fields:["Orden","Cliente","Vehículo","Servicio","Estado"], rows:[["OT-2026-0148","Tomas Morales","Toyota Corolla","Diagnóstico","En proceso"],["OT-2026-0147","Camila Soto","Hyundai Tucson","Mantención","Listo"],["OT-2026-0146","Diego Rojas","Kia Rio","Frenos","A espera"]] },
    inventario: { title:"Inventario", action:"Agregar repuesto", fields:["Código","Repuesto","Ubicación","Stock","Estado"], rows:[["FH-220","Filtro aceite","Estante A","2","Crítico"],["PF-118","Pastillas freno","Estante B","4","Bajo"],["OA-530","Aceite 5W-30","Depósito","6","Bajo"]] },
    compras: { title:"Compras", action:"Nueva compra", fields:["Documento","Proveedor","Fecha","Total","Estado"], rows:[["OC-2026-031","Distribuidora Norte","08/12/2026","$184.900","Pendiente"],["OC-2026-030","Repuestos Sur","07/12/2026","$92.400","Recibida"],["OC-2026-029","Lubricantes Chile","06/12/2026","$210.300","Recibida"]] },
    proveedores: { title:"Proveedores", action:"Nuevo proveedor", fields:["RUT","Proveedor","Contacto","Estado"], rows:[["76.123.456-7","Distribuidora Norte","ventas@norte.cl","Activo"],["77.234.567-8","Repuestos Sur","contacto@sur.cl","Activo"],["78.345.678-9","Lubricantes Chile","compras@lubricantes.cl","Activo"]] },
    reportes: { title:"Reportes", action:"Generar reporte", fields:["Reporte","Período","Responsable","Estado"], rows:[["Órdenes por estado","Diciembre 2026","Administrador","Disponible"],["Inventario crítico","Diciembre 2026","Administrador","Disponible"],["Ventas internas","Nov-Dic 2026","Administración","En preparación"]] },
    configuracion: { title:"Configuración", action:"Guardar cambios", fields:["Configuración","Descripción","Valor","Estado"], rows:[["Horario de atención","Atención presencial","08:30 - 18:30","Activo"],["Duración reserva","Intervalo estándar","60 minutos","Activo"],["Stock crítico","Aviso de inventario","3 unidades","Activo"]]}
  };
  const data = modules[moduleName];
  if (!data) return;
  let headers = data.fields.map(function (field) { return "<th>" + field + "</th>"; }).join("");
  let rows = data.rows.map(function (row) {
    return "<tr>" + row.map(function (cell, index) {
      if (index === row.length - 1) {
        const cls = /activo|confirmada|recibida|disponible|listo|proceso/i.test(cell) ? "status-success" : /pendiente|bajo|crítico|espera/i.test(cell) ? "status-warning" : "status-info";
        return '<td><span class="status ' + cls + '">' + cell + '</span></td>';
      }
      return "<td>" + (index === 0 ? "<strong>" + cell + "</strong>" : cell) + "</td>";
    }).join("") + "</tr>";
  }).join("");
  page.innerHTML =
    '<div class="page-heading"><div><h2>' + data.title + '</h2><p>Datos demostrativos para la administración del taller.</p></div><button class="btn btn-primary" type="button">' + data.action + '</button></div>' +
    '<section class="card"><div class="card-header"><h3>Listado de ' + data.title.toLowerCase() + '</h3><span class="demo-badge">DEMO</span></div>' +
    '<div class="card-body"><div class="toolbar"><div class="search-box"><svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/></svg><label class="sr-only" for="module-search">Buscar</label><input id="module-search" data-demo-search="#module-table" type="search" placeholder="Buscar en el listado"></div></div>' +
    '<div class="table-wrap"><table id="module-table"><thead><tr>' + headers + '</tr></thead><tbody>' + rows + '</tbody></table></div></div></section>';
})();
