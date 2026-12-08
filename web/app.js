// Logica de la pagina. Todo el texto que viene del servidor se pone con
// textContent (nunca innerHTML) para que una noticia con HTML no pueda
// ejecutar codigo en el navegador (XSS).
// El token vive solo en memoria: si se recarga la pagina hay que entrar de nuevo,
// a cambio de no dejarlo guardado en el navegador.

let token = null;
const $ = (id) => document.getElementById(id);

const ETIQUETAS = {
  probablemente_falsa: "Probablemente falsa",
  dudosa: "Dudosa",
  probablemente_verdadera: "Probablemente verdadera",
};
const RESPALDOS = {
  respaldada: "Un comunicado oficial la respalda",
  contradice: "Se parece a un comunicado oficial, pero cambia datos",
  parcial: "Se parece en parte a un comunicado oficial",
  sin_respaldo: "Ningún comunicado oficial la respalda",
};

async function pedir(url, opciones = {}) {
  const r = await fetch(url, opciones);
  const datos = await r.json().catch(() => ({}));
  if (!r.ok) {
    const detalle = typeof datos.detail === "string" ? datos.detail : (datos.error || "Error " + r.status);
    throw new Error(detalle);
  }
  return datos;
}

async function entrar() {
  $("msg-acceso").textContent = "";
  const cuerpo = new URLSearchParams({ username: $("email").value, password: $("password").value });
  try {
    const datos = await pedir("/auth/login", { method: "POST", body: cuerpo });
    token = datos.access_token;
    $("quien").textContent = $("email").value + " (" + datos.rol + ")";
    $("acceso").classList.add("oculto");
    $("analisis").classList.remove("oculto");
  } catch (e) {
    $("msg-acceso").textContent = e.message;
  }
}

async function registrar() {
  $("msg-acceso").textContent = "";
  try {
    await pedir("/auth/registro", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email: $("email").value, password: $("password").value }),
    });
    await entrar();
  } catch (e) {
    $("msg-acceso").textContent = e.message;
  }
}

function linea(padre, texto, etiqueta = "p") {
  const el = document.createElement(etiqueta);
  el.textContent = texto;
  padre.appendChild(el);
  return el;
}

function mostrar(r) {
  const caja = $("resultado");
  caja.replaceChildren();
  caja.className = "resultado " + r.etiqueta;
  linea(caja, ETIQUETAS[r.etiqueta] + " (probabilidad de ser falsa: " + Math.round(r.probabilidad_falsa * 100) + " %)", "h3");
  linea(caja, RESPALDOS[r.respaldo_oficial]);
  if (r.probabilidad_estilo !== null) {
    linea(caja, "Redacción parecida a noticias falsas: " + Math.round(r.probabilidad_estilo * 100) + " %");
  }
  if (r.datos_distintos.length) {
    linea(caja, "Datos que no aparecen en el comunicado: " + r.datos_distintos.join(", "));
  }
  if (r.comunicados_parecidos.length) {
    linea(caja, "Comunicados oficiales más parecidos:", "strong");
    const lista = document.createElement("ul");
    for (const c of r.comunicados_parecidos) {
      const item = document.createElement("li");
      if (c.url && c.url.startsWith("https://")) {
        const a = document.createElement("a");
        a.href = c.url;
        a.rel = "noopener noreferrer";
        a.target = "_blank";
        a.textContent = c.titulo;
        item.appendChild(a);
      } else {
        item.textContent = c.titulo;
      }
      item.appendChild(document.createTextNode(" — similitud " + Math.round(c.similitud * 100) + " %"));
      lista.appendChild(item);
    }
    caja.appendChild(lista);
  }
  caja.classList.remove("oculto");
}

async function analizar() {
  $("msg-analisis").textContent = "";
  try {
    const r = await pedir("/noticias/analizar", {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: "Bearer " + token },
      body: JSON.stringify({ texto: $("texto").value }),
    });
    mostrar(r);
  } catch (e) {
    $("msg-analisis").textContent = e.message;
    if (e.message.startsWith("Token")) salir();
  }
}

function salir() {
  token = null;
  $("analisis").classList.add("oculto");
  $("acceso").classList.remove("oculto");
  $("resultado").classList.add("oculto");
}

$("btn-login").addEventListener("click", entrar);
$("btn-registro").addEventListener("click", registrar);
$("btn-analizar").addEventListener("click", analizar);
$("btn-salir").addEventListener("click", salir);
