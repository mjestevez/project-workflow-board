(async () => {
  const box = document.querySelector("#notification-menu #notifications");
  if (!box) return;
  const toggle = box.querySelector("button");
  const test = box.querySelector("[data-test-push]");
  const note = box.querySelector("[role=status]");
  const say = message => { note.textContent = message; };
  const supported = window.isSecureContext && "serviceWorker" in navigator && "PushManager" in window
    && "Notification" in window;
  if (!supported) {
    toggle.hidden = true;
    if (/iPhone|iPad/.test(navigator.userAgent)) {
      box.hidden = false;
      say("Para recibir avisos, añade el tablero a la pantalla de inicio y ábrelo desde su icono.");
    }
    return;
  }
  let device, active = false;
  const call = async action => {
    const options = action === "key" ? {} : { method: "POST",
      body: new URLSearchParams({ subscription: JSON.stringify(device) }) };
    const response = await fetch("/push/" + action, options);
    if (!response.ok) throw Error();
    return response.json();
  };
  function render(enabled) {
    active = enabled;
    toggle.textContent = active ? "Desactivar avisos" : "Activar avisos";
    test.hidden = !active;
    box.hidden = false;
  }
  function failed() {
    say(Notification.permission === "denied"
      ? "Permite las notificaciones en los ajustes de este dispositivo y vuelve a intentarlo."
      : "No se pudieron configurar los avisos. Revisa la conexión y vuelve a iniciar sesión.");
  }
  let key;
  try {
    const config = await call("key");
    if (!config.publicKey) return;
    key = Uint8Array.from(atob(config.publicKey.replace(/-/g, "+").replace(/_/g, "/")), c => c.charCodeAt(0));
    const registration = await navigator.serviceWorker.getRegistration("/");
    device = await registration?.pushManager.getSubscription();
    render(device && (await call("status")).active);
  } catch { box.hidden = false; toggle.hidden = true; failed(); return; }

  toggle.onclick = async () => {
    toggle.disabled = test.disabled = true;
    try {
      if (active) {
        await call("unsubscribe");
        render(false);
        await device.unsubscribe();
        device = null;
        say("Avisos desactivados en este dispositivo.");
      } else {
        if (await Notification.requestPermission() !== "granted") {
          say("Para recibir avisos, permite las notificaciones en los ajustes del dispositivo.");
          return;
        }
        await navigator.serviceWorker.register("/notifications-sw.js");
        const registration = await navigator.serviceWorker.ready;
        device = await registration.pushManager.getSubscription();
        if (device && String(new Uint8Array(device.options.applicationServerKey)) !== String(key)) {
          await device.unsubscribe();
          device = null;
        }
        device ||= await registration.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: key });
        render((await call("subscribe")).active);
        say("Recibirás avisos de todos los tableros en este dispositivo.");
      }
    } catch { failed(); }
    finally { toggle.disabled = test.disabled = false; }
  };
  test.onclick = async () => {
    toggle.disabled = test.disabled = true;
    try {
      say("Enviando aviso…");
      say((await call("test")).sent ? "Aviso de prueba enviado." : "No se pudo enviar. Desactiva y activa los avisos.");
    } catch { failed(); }
    finally { toggle.disabled = test.disabled = false; }
  };
})();
