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
