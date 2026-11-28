# Seguridad

## Credenciales

La integración guarda la URL, el usuario y la contraseña en la entrada de
configuración de Home Assistant. No lee archivos de `.storage` ni escribe
credenciales en registros.

Si tu instalación cifra `config_entries` en reposo, esos datos se cifran con el
resto.

## Alcance de los permisos

El usuario del calendario sólo necesita lectura de la lista de tareas. La
integración no escribe, no borra y no modifica nada.

## Cómo reportar

Abrí un issue privado en GitHub o escribí a mauro@rosero.one. No publiques
credenciales ni capturas con datos del calendario.
