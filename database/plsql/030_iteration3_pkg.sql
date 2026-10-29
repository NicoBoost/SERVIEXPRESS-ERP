CREATE OR REPLACE PACKAGE PKG_SERVIEXPRESS_ITER3 AS
  PROCEDURE REGISTRAR_ENTRADA_RECEPCION(
    P_DETALLE_RECEPCION_ID IN NUMBER,
    P_USUARIO_ID IN NUMBER
  );

  PROCEDURE CONSUMIR_REPUESTO_ORDEN(
    P_REPUESTO_ORDEN_ID IN NUMBER,
    P_USUARIO_ID IN NUMBER
  );

  PROCEDURE EMITIR_BOLETA(
    P_ORDEN_ID IN NUMBER,
    P_FOLIO IN VARCHAR2,
    P_EMITIDA_EN IN TIMESTAMP WITH TIME ZONE,
    P_TOTAL IN NUMBER,
    P_DATOS_DOCUMENTO IN CLOB
  );
END PKG_SERVIEXPRESS_ITER3;
/

CREATE OR REPLACE PACKAGE BODY PKG_SERVIEXPRESS_ITER3 AS
  PROCEDURE REGISTRAR_ENTRADA_RECEPCION(
    P_DETALLE_RECEPCION_ID IN NUMBER,
    P_USUARIO_ID IN NUMBER
  ) IS
    V_RECIBIDA NUMBER;
    V_DANADA NUMBER;
    V_RECEPCION_ID NUMBER;
    V_ORDEN_COMPRA_ID NUMBER;
    V_DETALLE_ORDEN_ID NUMBER;
    V_REPUESTO_ID NUMBER;
    V_ESTADO_RECEPCION VARCHAR2(12);
    V_ESTADO_ORDEN VARCHAR2(12);
    V_REFERENCIA VARCHAR2(60);
    V_OBSERVACION VARCHAR2(1500);
    V_OBSERVACION_LINEA VARCHAR2(500);
    V_STOCK NUMBER;
    V_CANTIDAD NUMBER;
    V_CANTIDAD_ORDEN NUMBER;
    V_RECIBIDO_TOTAL NUMBER;
    V_EXISTE NUMBER;
  BEGIN
    IF P_USUARIO_ID IS NULL THEN
      RAISE_APPLICATION_ERROR(-20304, 'El usuario receptor es obligatorio.');
    END IF;
    SELECT "cantidad_recibida", "cantidad_danada", "recepcion_id",
           "detalle_orden_id", "observaciones"
      INTO V_RECIBIDA, V_DANADA, V_RECEPCION_ID,
           V_DETALLE_ORDEN_ID, V_OBSERVACION_LINEA
      FROM "purchasing_detallerecepcion"
     WHERE "id" = P_DETALLE_RECEPCION_ID
       FOR UPDATE;

    SELECT "estado", "numero_documento", "observaciones", "orden_compra_id"
      INTO V_ESTADO_RECEPCION, V_REFERENCIA, V_OBSERVACION, V_ORDEN_COMPRA_ID
      FROM "purchasing_recepcion"
     WHERE "id" = V_RECEPCION_ID
       FOR UPDATE;
    SELECT "estado"
      INTO V_ESTADO_ORDEN
      FROM "purchasing_ordencompra"
      WHERE "id" = V_ORDEN_COMPRA_ID
       FOR UPDATE;
    SELECT "repuesto_id", "cantidad"
      INTO V_REPUESTO_ID, V_CANTIDAD_ORDEN
      FROM "purchasing_detalleordencompra"
     WHERE "id" = V_DETALLE_ORDEN_ID
       FOR UPDATE;

    IF V_ESTADO_RECEPCION <> 'REGISTRADA'
       OR V_ESTADO_ORDEN NOT IN ('ENVIADA', 'PARCIAL') THEN
      RAISE_APPLICATION_ERROR(-20301, 'La recepción o la orden no está habilitada.');
    END IF;
    IF V_RECIBIDA <= 0 OR V_DANADA < 0 OR V_DANADA > V_RECIBIDA THEN
      RAISE_APPLICATION_ERROR(-20302, 'Las cantidades de recepción no son válidas.');
    END IF;
    SELECT NVL(SUM(DR."cantidad_recibida"), 0)
      INTO V_RECIBIDO_TOTAL
      FROM "purchasing_detallerecepcion" DR
      JOIN "purchasing_recepcion" R ON R."id" = DR."recepcion_id"
     WHERE DR."detalle_orden_id" = V_DETALLE_ORDEN_ID
       AND R."estado" <> 'ANULADA';
    IF V_RECIBIDO_TOTAL > V_CANTIDAD_ORDEN THEN
      RAISE_APPLICATION_ERROR(-20305, 'La recepción supera la cantidad ordenada.');
    END IF;
    SELECT COUNT(*)
      INTO V_EXISTE
      FROM "inventario_movimiento"
     WHERE "recepcion_detalle_id" = P_DETALLE_RECEPCION_ID;
    IF V_EXISTE > 0 THEN
      RETURN;
    END IF;

    SELECT "stock_actual"
      INTO V_STOCK
      FROM "inventario_repuesto"
     WHERE "id" = V_REPUESTO_ID
       FOR UPDATE;

    V_CANTIDAD := V_RECIBIDA - V_DANADA;
    IF V_CANTIDAD = 0 THEN
      RETURN;
    END IF;

    UPDATE "inventario_repuesto"
       SET "stock_actual" = V_STOCK + V_CANTIDAD,
           "actualizado_en" = SYSTIMESTAMP
     WHERE "id" = V_REPUESTO_ID;

    INSERT INTO "inventario_movimiento" (
      "repuesto_id", "registrado_por_id", "registrado_por_usuario_id",
      "recepcion_detalle_id", "repuesto_orden_id", "tipo", "delta",
      "referencia", "observacion", "creado_en"
    ) VALUES (
      V_REPUESTO_ID, NULL, P_USUARIO_ID, P_DETALLE_RECEPCION_ID, NULL,
      'ENTRADA', V_CANTIDAD, V_REFERENCIA,
      SUBSTR(
        TO_CHAR(V_CANTIDAD) || ' unidades aceptadas. '
        || NVL(V_OBSERVACION_LINEA, V_OBSERVACION),
        1, 500
      ),
      SYSTIMESTAMP
    );
  EXCEPTION
    WHEN NO_DATA_FOUND THEN
      RAISE_APPLICATION_ERROR(-20303, 'El detalle, recepción o repuesto no existe.');
  END REGISTRAR_ENTRADA_RECEPCION;

  PROCEDURE CONSUMIR_REPUESTO_ORDEN(
    P_REPUESTO_ORDEN_ID IN NUMBER,
    P_USUARIO_ID IN NUMBER
  ) IS
    V_ORDEN_ID NUMBER;
    V_REPUESTO_ID NUMBER;
    V_CANTIDAD NUMBER;
    V_ESTADO VARCHAR2(24);
    V_NUMERO VARCHAR2(24);
    V_STOCK NUMBER;
    V_EXISTE NUMBER;
  BEGIN
    IF P_USUARIO_ID IS NULL THEN
      RAISE_APPLICATION_ERROR(-20314, 'El usuario que consume repuestos es obligatorio.');
    END IF;
    SELECT RO."orden_id", RO."repuesto_id", RO."cantidad", O."estado", O."numero"
      INTO V_ORDEN_ID, V_REPUESTO_ID, V_CANTIDAD, V_ESTADO, V_NUMERO
      FROM "workorders_repuestoorden" RO
      JOIN "workorders_ordenservicio" O ON O."id" = RO."orden_id"
     WHERE RO."id" = P_REPUESTO_ORDEN_ID
       FOR UPDATE OF RO."cantidad", O."estado";

    IF V_ESTADO <> 'EN_REPARACION' OR V_CANTIDAD <= 0 THEN
      RAISE_APPLICATION_ERROR(-20311, 'La orden no está habilitada para consumir repuestos.');
    END IF;
    SELECT COUNT(*)
      INTO V_EXISTE
      FROM "inventario_movimiento"
     WHERE "repuesto_orden_id" = P_REPUESTO_ORDEN_ID;
    IF V_EXISTE > 0 THEN
      RETURN;
    END IF;

    SELECT "stock_actual"
      INTO V_STOCK
      FROM "inventario_repuesto"
     WHERE "id" = V_REPUESTO_ID
       FOR UPDATE;
    IF V_STOCK < V_CANTIDAD THEN
      RAISE_APPLICATION_ERROR(-20312, 'Stock insuficiente para finalizar la orden.');
    END IF;

    UPDATE "inventario_repuesto"
       SET "stock_actual" = V_STOCK - V_CANTIDAD,
           "actualizado_en" = SYSTIMESTAMP
     WHERE "id" = V_REPUESTO_ID;
    INSERT INTO "inventario_movimiento" (
      "repuesto_id", "registrado_por_id", "registrado_por_usuario_id",
      "recepcion_detalle_id", "repuesto_orden_id", "tipo", "delta",
      "referencia", "observacion", "creado_en"
    ) VALUES (
      V_REPUESTO_ID, NULL, P_USUARIO_ID, NULL, P_REPUESTO_ORDEN_ID,
      'SALIDA', -V_CANTIDAD, V_NUMERO,
      'Consumo aplicado al finalizar la orden ' || V_NUMERO || '.',
      SYSTIMESTAMP
    );
  EXCEPTION
    WHEN NO_DATA_FOUND THEN
      RAISE_APPLICATION_ERROR(-20313, 'La línea de orden o el repuesto no existe.');
  END CONSUMIR_REPUESTO_ORDEN;

  PROCEDURE EMITIR_BOLETA(
    P_ORDEN_ID IN NUMBER,
    P_FOLIO IN VARCHAR2,
    P_EMITIDA_EN IN TIMESTAMP WITH TIME ZONE,
    P_TOTAL IN NUMBER,
    P_DATOS_DOCUMENTO IN CLOB
  ) IS
    V_ESTADO VARCHAR2(24);
    V_EXISTE NUMBER;
    V_TOTAL_ORDEN NUMBER;
  BEGIN
    IF P_FOLIO IS NULL OR TRIM(P_FOLIO) IS NULL THEN
      RAISE_APPLICATION_ERROR(-20327, 'El folio interno es obligatorio.');
    END IF;
    SELECT "estado"
      INTO V_ESTADO
      FROM "workorders_ordenservicio"
     WHERE "id" = P_ORDEN_ID
       FOR UPDATE;
    IF V_ESTADO <> 'TERMINADA' THEN
      RAISE_APPLICATION_ERROR(-20321, 'Solo se factura una orden terminada.');
    END IF;
    IF P_EMITIDA_EN IS NULL OR P_TOTAL IS NULL OR P_TOTAL < 0
       OR P_DATOS_DOCUMENTO IS NULL THEN
      RAISE_APPLICATION_ERROR(-20322, 'Los datos del documento no son válidos.');
    END IF;

    SELECT COUNT(*)
      INTO V_EXISTE
      FROM "billing_boleta"
     WHERE "orden_servicio_id" = P_ORDEN_ID;
    IF V_EXISTE > 0 THEN
      RAISE_APPLICATION_ERROR(-20323, 'La orden ya tiene una boleta.');
    END IF;

    SELECT NVL(SUM("horas" * "precio_hora"), 0)
      INTO V_TOTAL_ORDEN
      FROM "workorders_detalleservicio"
     WHERE "orden_id" = P_ORDEN_ID;
    SELECT V_TOTAL_ORDEN + NVL(SUM(RO."cantidad" * RO."precio_unitario"), 0)
      INTO V_TOTAL_ORDEN
      FROM "workorders_repuestoorden" RO
     WHERE RO."orden_id" = P_ORDEN_ID;
    IF ROUND(V_TOTAL_ORDEN, 2) <> ROUND(P_TOTAL, 2) THEN
      RAISE_APPLICATION_ERROR(-20324, 'El total no coincide con los detalles de la orden.');
    END IF;

    INSERT INTO "billing_boleta" (
      "orden_servicio_id", "folio", "tipo_documento", "emitida_en",
      "total", "datos_documento", "creada_en"
    ) VALUES (
      P_ORDEN_ID, P_FOLIO, 'INTERNO', P_EMITIDA_EN,
      P_TOTAL, P_DATOS_DOCUMENTO, SYSTIMESTAMP
    );
  EXCEPTION
    WHEN NO_DATA_FOUND THEN
      RAISE_APPLICATION_ERROR(-20325, 'La orden de servicio no existe.');
    WHEN DUP_VAL_ON_INDEX THEN
      RAISE_APPLICATION_ERROR(-20326, 'El folio o la boleta ya existe.');
  END EMITIR_BOLETA;
END PKG_SERVIEXPRESS_ITER3;
/
