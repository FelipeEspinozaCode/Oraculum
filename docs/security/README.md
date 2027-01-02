# Seguridad y verificación del propietario

## Documentos

- [`OWNER-VERIFICATION-CHECKLIST.md`](./OWNER-VERIFICATION-CHECKLIST.md): copia literal de la checklist de cierre de la auditoría `run-2`. Se copió el 2027-01-02 desde `C:\Users\bajol\security-audit-skill\oraculum\run-2\OWNER-VERIFICATION-CHECKLIST.md`. El artefacto original no se modificó.
- [`FRONTEND-PAYMENTS-GATE.md`](./FRONTEND-PAYMENTS-GATE.md): puerta obligatoria para desplegar el frontend y, sobre todo, para habilitar cobros reales. Complementa la checklist anterior; no la sustituye.

## Cómo usarlas

- Son listas de verificación humanas, no hallazgos confirmados ni tareas que pueda resolver el código por sí solo.
- La verificación del entorno desplegado es de solo lectura y basada en evidencia. No se envían ráfagas ni tráfico de prueba a producción.
- Las pruebas activas de pagos se hacen únicamente con el sandbox del proveedor o en un entorno aislado aprobado.
- No se pegan secretos, tokens, contraseñas, firmas de webhook ni hashes en issues, PRs, chats o documentos. Los valores se registran redactados o por referencia al gestor de secretos.
- Una casilla solo se marca con fecha, evidencia y responsable. Un resultado parcial no convierte un punto en verificado.
