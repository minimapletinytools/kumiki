/** Render render.html to a PNG with a clear background: electron render.cjs <stl folder> <three folder> <out.png> */
const { app, BrowserWindow } = require('electron');
const fs = require('fs');
const path = require('path');
const { pathToFileURL } = require('url');

const [stl, three, out] = process.argv.slice(-3);
app.commandLine.appendSwitch('allow-file-access-from-files');
app.whenReady().then(async () => {
    const win = new BrowserWindow({ show: false, width: 2048, height: 2048, transparent: true, frame: false,
        webPreferences: { offscreen: true, webSecurity: false } });
    const page = pathToFileURL(path.join(__dirname, 'render.html'));
    page.searchParams.set('stl', pathToFileURL(stl).href);
    page.searchParams.set('three', pathToFileURL(three).href);
    await win.loadURL(page.href);
    for (let tries = 0; tries < 200 && !(await win.webContents.executeJavaScript('window.DONE === true')); tries++) {
        await new Promise((resolve) => setTimeout(resolve, 100));
    }
    const url = await win.webContents.executeJavaScript("document.querySelector('canvas').toDataURL('image/png')");
    fs.writeFileSync(out, Buffer.from(url.split(',')[1], 'base64'));
    app.quit();
}).catch((error) => {
    console.error(error);
    app.exit(1);
});
