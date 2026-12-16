const fs = require('fs');
const path = require('path');

const manifestPath = path.join(__dirname, 'android', 'app', 'src', 'main', 'AndroidManifest.xml');

if (!fs.existsSync(manifestPath)) {
  console.error('No se encontró AndroidManifest.xml. Ejecutá primero: npx cap add android');
  process.exit(1);
}

let xml = fs.readFileSync(manifestPath, 'utf8');

const permissions = [
  '<uses-permission android:name="android.permission.INTERNET" />',
  '<uses-permission android:name="android.permission.CAMERA" />',
  '<uses-permission android:name="android.permission.READ_MEDIA_IMAGES" />',
  '<uses-permission android:name="android.permission.READ_EXTERNAL_STORAGE" android:maxSdkVersion="32" />',
  '<uses-permission android:name="android.permission.WRITE_EXTERNAL_STORAGE" android:maxSdkVersion="29" />',
  '<uses-permission android:name="android.permission.POST_NOTIFICATIONS" />'
];

permissions.forEach(perm => {
  const permName = perm.match(/android:name="([^"]+)"/)[1];
  if (!xml.includes(permName)) {
    xml = xml.replace('<application', `    ${perm}\n    <application`);
  }
});

// Permitir abrir WhatsApp (Android 11+ package visibility)
const queriesBlock = `
    <queries>
        <package android:name="com.whatsapp" />
        <package android:name="com.whatsapp.w4b" />
        <intent>
            <action android:name="android.intent.action.VIEW" />
            <data android:scheme="https" />
        </intent>
    </queries>
`;

if (!xml.includes('<queries>')) {
  xml = xml.replace('</manifest>', `${queriesBlock}</manifest>`);
}

fs.writeFileSync(manifestPath, xml, 'utf8');
console.log('Permisos de Cámara, Galería, Notificaciones y WhatsApp configurados en AndroidManifest.xml');
