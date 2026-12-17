# Control Frescos PRO — Proyecto Android (.APK)

Este repositorio contiene la aplicación web (`www/`) y su integración con **Capacitor** para generar un APK instalable en Android. Incluye configuración para Cámara, Galería, Notificaciones y WhatsApp.

---

## Opción 1: Compilar el APK en tu PC (con Android Studio)

### Requisitos previos:
- **Node.js** (v18 o superior)
- **Android Studio** (con Android SDK instalado)

### Pasos:
1. Abrí una terminal en la raíz de este repositorio.
2. Instalá las dependencias y generá la carpeta nativa `android`:
   ```bash
   npm install
   npx cap add android
   node configure-android.js
   npx cap sync android
   ```
3. Abrí el proyecto en Android Studio o compilá directamente por consola:
   - **Por consola (genera el APK directo):**
     - En Windows:
       ```cmd
       cd android
       gradlew.bat assembleDebug
       ```
     - En Mac / Linux:
       ```bash
       cd android
       chmod +x gradlew
       ./gradlew assembleDebug
       ```
     El instalador quedará en: `android/app/build/outputs/apk/debug/app-debug.apk`.
   - **Con Android Studio:**
     ```bash
     npx cap open android
     ```
     Luego en el menú superior: **Build > Build Bundle(s) / APK(s) > Build APK(s)**.

---

## Opción 2: Compilar el APK gratis en la nube (sin instalar nada en tu PC)

El workflow `.github/workflows/build-apk.yml` está en la raíz del repositorio y compila el APK al hacer push a cualquier rama o al ejecutarlo manualmente desde **Actions**. Al finalizar, descargá el artifact **`ControlFrescosPRO-APK`** e instalalo en tu celular Android.

---

## OCR de facturas con dos motores

El escáner usa **PaddleOCR PP-StructureV3** con el reconocedor latino/español como resultado principal y procesa la misma imagen con **Google Document AI Invoice Parser** para comparar campos y renglones. La app muestra ambos conteos, permite alternar resultados y mantiene la revisión manual antes de ingresar productos. Tesseract local sigue disponible como alternativa.

Los motores se ejecutan en un servicio Docker independiente; la app solo envía la imagen al endpoint protegido. Las credenciales de Google y PaddleOCR nunca se guardan en la app. El servicio acepta imágenes JPG, PNG, WEBP o TIFF de hasta 10 MB, no las persiste y requiere que ambos motores respondan para entregar una comparación.

### Desplegar el servicio OCR

1. En Google Cloud, habilitá Document AI, creá un procesador **Invoice Parser** en español y asigná al service account del servidor el rol `roles/documentai.apiUser`.
2. Copiá `ocr_service/.env.example` a `.env` en la raíz del repositorio. Completá el proyecto, la región y el ID del procesador. Configurá `OCR_ALLOWED_ORIGINS` con el origen real de la app y generá un token con `openssl rand -hex 32`.
3. Instalá las credenciales de Google en el servidor fuera del repositorio y apuntá `GOOGLE_APPLICATION_CREDENTIALS_FILE` a esa ruta. También se puede usar Application Default Credentials del servidor si se adapta el montaje del archivo en `compose.yaml`.
4. Construí y arrancá el servicio:
   ```bash
   docker compose up --build -d
   docker compose ps
   ```
   El servicio queda enlazado a `127.0.0.1:8000`; publicalo mediante un proxy inverso con HTTPS. No expongas Uvicorn directamente a Internet.
5. En el escáner, abrí **Conexión al servicio OCR seguro**, ingresá `https://<tu-dominio>/api/compare` y el mismo `OCR_API_TOKEN` configurado en el servidor. El token de acceso se conserva solo en la sesión del navegador y la URL, en el almacenamiento local de ese dispositivo.

La primera factura puede tardar más mientras PP-StructureV3 descarga sus modelos. Revisá `docker compose logs -f ocr` ante errores de configuración o de los proveedores.

### Pruebas de normalización OCR

```bash
python -m unittest discover -s ocr_service/tests
```
