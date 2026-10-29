CREATE OR REPLACE PACKAGE PKG_INVENTARIO AS
  PROCEDURE AJUSTAR_STOCK(
    P_REPUESTO_ID IN NUMBER,
    P_TIPO IN VARCHAR2,
    P_DELTA IN NUMBER,
    P_EMPLEADO_ID IN NUMBER,
    P_USUARIO_ID IN NUMBER,
    P_REFERENCIA IN VARCHAR2,
    P_OBSERVACION IN VARCHAR2
  );
END PKG_INVENTARIO;
/

CREATE OR REPLACE PACKAGE BODY PKG_INVENTARIO AS
  PROCEDURE AJUSTAR_STOCK(
    P_REPUESTO_ID IN NUMBER,
    P_TIPO IN VARCHAR2,
    P_DELTA IN NUMBER,
    P_EMPLEADO_ID IN NUMBER,
    P_USUARIO_ID IN NUMBER,
    P_REFERENCIA IN VARCHAR2,
    P_OBSERVACION IN VARCHAR2
  ) IS
    V_STOCK_ACTUAL NUMBER;
  BEGIN
    IF P_DELTA IS NULL OR P_DELTA = 0 THEN
      RAISE_APPLICATION_ERROR(-20001, 'El cambio de stock no puede ser cero.');
    END IF;

    IF P_DELTA != TRUNC(P_DELTA) THEN
      RAISE_APPLICATION_ERROR(-20006, 'La cantidad debe ser un número entero.');
    END IF;

    IF P_TIPO IS NULL OR P_TIPO NOT IN ('ENTRADA', 'SALIDA', 'AJUSTE') THEN
      RAISE_APPLICATION_ERROR(-20002, 'Tipo de movimiento no válido.');
    END IF;
    IF P_USUARIO_ID IS NULL OR TRIM(P_OBSERVACION) IS NULL THEN
      RAISE_APPLICATION_ERROR(-20007, 'El usuario y motivo del movimiento son obligatorios.');
    END IF;

    IF (P_TIPO = 'ENTRADA' AND P_DELTA < 0)
       OR (P_TIPO = 'SALIDA' AND P_DELTA > 0) THEN
      RAISE_APPLICATION_ERROR(-20003, 'El signo no corresponde al tipo de movimiento.');
    END IF;

    SELECT "stock_actual"
      INTO V_STOCK_ACTUAL
      FROM "inventario_repuesto"
     WHERE "id" = P_REPUESTO_ID
       FOR UPDATE;

    IF V_STOCK_ACTUAL + P_DELTA < 0 THEN
      RAISE_APPLICATION_ERROR(-20004, 'Stock insuficiente para registrar la salida.');
    END IF;

    UPDATE "inventario_repuesto"
       SET "stock_actual" = V_STOCK_ACTUAL + P_DELTA,
           "actualizado_en" = SYSTIMESTAMP
     WHERE "id" = P_REPUESTO_ID;

    INSERT INTO "inventario_movimiento" (
      "repuesto_id",
      "registrado_por_id",
      "registrado_por_usuario_id",
      "recepcion_detalle_id",
      "repuesto_orden_id",
      "tipo",
      "delta",
      "referencia",
      "observacion",
      "creado_en"
    ) VALUES (
      P_REPUESTO_ID,
      P_EMPLEADO_ID,
      P_USUARIO_ID,
      NULL,
      NULL,
      P_TIPO,
      P_DELTA,
      NVL(TRIM(P_REFERENCIA), 'AJUSTE-MANUAL'),
      P_OBSERVACION,
      SYSTIMESTAMP
    );
  EXCEPTION
    WHEN NO_DATA_FOUND THEN
      RAISE_APPLICATION_ERROR(-20005, 'El repuesto solicitado no existe.');
  END AJUSTAR_STOCK;
END PKG_INVENTARIO;
/
