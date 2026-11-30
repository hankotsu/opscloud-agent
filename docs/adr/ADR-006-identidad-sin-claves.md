# ADR-006 · Identidad sin claves de larga duración

- **Estado:** Aceptado
- **Decisión:**
  - **Runtime:** cada Lambda tiene un rol IAM propio con mínimo privilegio (matriz en `docs/04_seguridad.md`).
    Bedrock se invoca con IAM; no hay API keys.
  - **Clientes:** la Function URL usa `AWS_IAM`, y el cliente firma con SigV4 (`scripts/ask_remote.py`) usando
    credenciales temporales de `aws login` (se rotan cada 15 minutos; no hay access keys).
  - **CI/CD:** GitHub Actions asume `opscloud-github-deploy` vía OIDC. La confianza se limita a la rama `main` y al
    environment `dev` del repositorio. No hay secretos AWS en GitHub.
  - **Local:** `aws login` con la identidad del proyecto (rol `AccountFullAccessRole`), sin access keys de larga
    duración. `.env` sin secretos (está en `.gitignore`); `OPSCLOUD_API_KEY` es opcional y solo para la API local.
- **Trade-off aceptado:** El rol de despliegue usa `PowerUserAccess` más IAM acotado a `opscloud-dev-*`. Es
  razonable para un entorno académico de una sola cuenta. En producción se reemplaza por políticas por servicio y
  límites de permisos (permissions boundary).
