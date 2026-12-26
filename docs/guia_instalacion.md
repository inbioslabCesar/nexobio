# Guía de instalación de NexoBio en un laboratorio

Para instalar a distancia un Hemax 53 conectado a NexoBio y a `base-php`.

Hay **tres lugares** y cada paso se hace en uno solo:

| Lugar | Qué es |
|---|---|
| **SERVIDOR** | El hosting de `base-php` (ventana SSH) |
| **LAPTOP** | La computadora del laboratorio conectada al analizador (acceso remoto) |
| **ANALIZADOR** | La pantalla del Hemax (lo maneja alguien en el laboratorio) |

```
Hemax  --cable de red-->  LAPTOP (NexoBio)  --internet, https-->  SERVIDOR (base-php)
```

## 0. Antes de la cita

Pide al laboratorio:

- [ ] Laptop con Windows 10 u 11, con al menos **20 GB libres** e internet.
- [ ] Clave de administrador de Windows.
- [ ] Programa de acceso remoto instalado.
- [ ] Un cable de red entre el Hemax y la laptop.
- [ ] Una persona en el sitio para cables, equipo y avisos de permiso de Windows.
- [ ] Que el puerto de red de la laptop **no lo use otro equipo**.

Ten preparado:

- [ ] El paquete `nexobio-windows.zip`.
- [ ] El nombre interno del laboratorio en `base-php` (se llama `EMPRESA` en los comandos).
- [ ] La dirección: `https://DOMINIO/src/lis/api/resultados.php`

## 1. SERVIDOR: preparar el laboratorio

### 1.1 El sitio debe tener el módulo

```bash
cd ~/domains/DOMINIO/public_html && ls src/lis
```

Si no existe, el sitio está desactualizado. **No subas todo el proyecto encima.** Primero haz un respaldo (comprime `public_html` fuera de la carpeta pública) y compara el sitio con el repositorio para armar un paquete solo con los cambios. Después de actualizar, crea la cuenta de engineer:

```bash
php scripts/crear_acceso_engineer.php
```

### 1.2 Crear las tablas

```bash
EMPRESA=NOMBRE php scripts/lis_configurar.php tablas
```

> **Importante:** cada laboratorio tiene su propia base de datos. Sin `EMPRESA=NOMBRE` el comando escribe en la base equivocada.

### 1.3 Buscar el número del hemograma

El número puede ser distinto en cada laboratorio.

```bash
EMPRESA=NOMBRE php -r '$_SERVER["HTTP_HOST"]="localhost"; require "src/conexion/conexion.php"; foreach($pdo->query("SELECT id,nombre FROM examenes WHERE nombre LIKE \"%hemograma%\"") as $r) echo $r["id"]."  ".$r["nombre"]."\n";'
```

### 1.4 Cargar las equivalencias

```bash
EMPRESA=NOMBRE php scripts/lis_configurar.php equivalencias NUMERO
```

Deben salir **12**. Si salen menos, ese laboratorio usa otros nombres de parámetros y hay que revisarlo antes de seguir.

### 1.5 Crear la clave del laboratorio

```bash
EMPRESA=NOMBRE php scripts/lis_configurar.php clave "Hemax NOMBRE"
```

Se muestra **una sola vez**. Cópiala al portapapeles; no la fotografíes ni la envíes por chat. Usa una clave distinta por laboratorio.

## 2. LAPTOP: instalar NexoBio

1. Copia `nexobio-windows.zip` y descomprímelo en una carpeta propia, por ejemplo `C:\NexoBio-instalar`.
2. Doble clic en `Instalar.cmd` y acepta el permiso de administrador.
3. Contesta:

| Pregunta | Respuesta |
|---|---|
| Clave de PostgreSQL | Inventa una distinta por laboratorio y guárdala |
| Dirección | La del paso 0 |
| Clave que entregó el sistema | La del paso 1.5 |

Debe terminar en verde: **"NexoBio quedó instalado"**.

Si dejaste la dirección vacía, o quieres cambiarla después, abre PowerShell como administrador en la carpeta descomprimida:

```powershell
powershell -ExecutionPolicy Bypass -File .\configurar-envio.ps1
```

Comprueba la clave antes de guardar y debe terminar en **"Envio activado"**.

## 3. LAPTOP y ANALIZADOR: la red

1. Conecta el cable.
2. En la laptop: `Windows + R` → `ncpa.cpl` → Ethernet → Propiedades → IPv4:

| Campo | Valor |
|---|---|
| Dirección IP | `192.168.50.1` |
| Máscara | `255.255.255.0` |
| Puerta de enlace y DNS | vacíos |

3. En el Hemax: IP del equipo `192.168.50.2`, máscara `255.255.255.0`, servidor `192.168.50.1`, puerto `6661`.
4. En la laptop: `ping 192.168.50.2` debe responder.
5. Desactiva la suspensión: Configuración → Sistema → Energía.

## 4. Prueba completa

1. En `base-php`, crea una orden de prueba con hemograma y copia su **código de muestra**.
2. En el Hemax: **borra el ID**, escribe o escanea el código y corre una muestra.
3. En NexoBio aparece **"En espera"**: falta autorizar el equipo.
4. **SERVIDOR:**

```bash
EMPRESA=NOMBRE php scripts/lis_configurar.php equipos activar hemax53-ha5000@192.168.50.2
```

5. En un minuto pasa a **"Enviado"**.
6. En `base-php`: **Resultados de equipos** → Aceptar marcados → guardar → validar → imprimir el PDF.
7. Compara los valores con los del Hemax.

## Genrui KT-40 (3 diferenciales)

Los pasos del servidor y de la laptop son los mismos. Cambia lo siguiente.

**En el equipo**, pantalla de comunicación (anota antes lo que tenía):

| Campo | Valor |
|---|---|
| Dirección IP | `192.168.50.3` |
| Máscara | `255.255.255.0` |
| Puerta por omisión | `192.168.50.1` |
| Protocolo | `HL7` |
| IP y puerto del LIS | `192.168.50.1`, `6661` |
| Transmisión sincrónica ACK | marcada, 10 segundos |
| Comunicación automática | marcada |
| Recuperación automática desde LIS | sin marcar |
| Histogramas | `Bitmap` |

Si cambiar la fecha del equipo provoca errores de reactivo, devuélvela a la anterior.

**En el servidor:**

```bash
EMPRESA=NOMBRE php scripts/lis_configurar.php equivalencias NUMERO genrui-kt40
EMPRESA=NOMBRE php scripts/lis_configurar.php equipos activar genrui-kt40@192.168.50.3
```

Deben salir **10** equivalencias. El equipo se puede activar después de que envíe su primera muestra.

El diferencial (segmentados, linfocitos y monocitos) aparece **sin marcar** en "Resultados de equipos": Gran% incluye eosinófilos y basófilos, y MID% agrupa monocitos, eosinófilos y basófilos. El laboratorio decide en cada resultado si lo usa.

Con varios analizadores se usa una sola laptop y un switch.

## 5. Antes de despedirte

- [ ] **Reinicia la laptop** y comprueba que NexoBio abre solo y muestra "Todo funciona".
- [ ] Corre una segunda muestra y verifica que llega sin tocar nada.
- [ ] Explica al personal: **borrar el ID y escanear en cada muestra**. El Hemax suma 1 al código anterior, y ese código no vale.
- [ ] Anota: laboratorio, fecha, versión instalada y quién tiene las claves.

## 6. Si algo falla

| Lo que ves | Causa | Qué hacer |
|---|---|---|
| `No space left on device` | Disco lleno | Liberar espacio y volver a ejecutar el instalador |
| "No se puede acceder" a la pantalla | NexoBio apagado | Ver abajo el diagnóstico |
| `Not Found` en la pantalla | Ruta web mal configurada | Volver a ejecutar el instalador |
| "NexoBio no esta instalado en esta computadora" | Ventana equivocada | Ejecutarlo en la laptop |
| "La clave no es valida" | Clave mal pegada o de otro laboratorio | Crear otra (paso 1.5) |
| "En espera" permanente | Equipo sin autorizar, envío sin configurar o sin internet | Pasos 4.4 y 2 |
| "No se pudo enviar" | El servidor rechazó el resultado | Revisar Soporte y pulsar Reintentar |
| "Sin orden" en `base-php` | Código mal escrito o sumado por el equipo | Asignar la orden a mano, o descartar |
| No llega nada a NexoBio | Cable, IP o puerto | `ping 192.168.50.2` y revisar el paso 3 |
| Aparece `~` al pegar en SSH | Error al pegar | Borrar el carácter antes de Enter |

**Diagnóstico** (LAPTOP, PowerShell como administrador):

```powershell
Get-ScheduledTaskInfo NexoBio | Format-List LastRunTime, LastTaskResult
Get-Content C:\ProgramData\NexoBio\logs\nexobio.log -Tail 25
```

El archivo `C:\ProgramData\NexoBio\nexobio.env` tiene claves: no lo fotografíes ni lo envíes.

## Límites actuales

- Están soportados el Hemax 53 y el Genrui KT-40. Otro analizador necesita su manual o una corrida de muestra.
- Solo conexión por red con HL7: no hay ASTM ni puerto serial.
- La pantalla de NexoBio solo se abre en la laptop, porque no tiene inicio de sesión.
- No hay copia de seguridad automática de la laptop. Los resultados aceptados quedan en `base-php`.
- El cobro del módulo desde el panel del engineer está pendiente.
